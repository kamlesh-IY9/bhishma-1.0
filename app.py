import streamlit as st
import asyncio
import time
from pathlib import Path
import json
import zipfile
import re
from typing import Dict, Any
from datetime import datetime
from services.course_generator import CourseGenerator
from utils.document_processor import DocumentProcessor
from generators.xapi_generator import xAPIGenerator_instance
from utils.logger import logger, log_activity
from utils.course_loader import CourseLoader
from config import UPLOADS_DIR, OUTPUT_DIR

# Log app startup immediately
try:
    logger.info("=" * 80)
    logger.info("Application Starting")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    logger.info(f"Python version: {__import__('sys').version}")
    log_activity("Streamlit application initialized", {"startup_time": datetime.now().isoformat()})
except Exception as e:
    print(f"Warning: Could not initialize logging: {e}")

# Page configuration
st.set_page_config(
    page_title="Course Generation System",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

import streamlit as st
import asyncio
import time
from pathlib import Path
import json
import zipfile
import re
from typing import Dict, Any
from datetime import datetime
from services.course_generator import CourseGenerator
from utils.document_processor import DocumentProcessor
from generators.xapi_generator import xAPIGenerator_instance
from utils.logger import logger, log_activity
from utils.course_loader import CourseLoader
from config import UPLOADS_DIR, OUTPUT_DIR

# Log app startup immediately
try:
    logger.info("=" * 80)
    logger.info("Application Starting")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    logger.info(f"Python version: {__import__('sys').version}")
    log_activity("Streamlit application initialized", {"startup_time": datetime.now().isoformat()})
except Exception as e:
    print(f"Warning: Could not initialize logging: {e}")

# Page configuration
st.set_page_config(
    page_title="Course Generation System",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced CSS for modern step-by-step UI
st.markdown("""
<style>
    /* Dark theme background */
    .stApp {
        background: linear-gradient(135deg, #0f0f23 0%, #1a1a2e 50%, #16213e 100%);
        color: #ffffff;
    }

    /* Main content area */
    .main .block-container {
        background-color: rgba(26, 26, 46, 0.95);
        padding: 2rem 1.5rem;
        border-radius: 20px;
        box-shadow: 0 8px 32px rgba(0,0,0,0.3);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        margin: 1rem auto;
        max-width: 1200px;
        width: 95%;
    }

    /* Responsive padding for main container */
    @media (min-width: 768px) {
        .main .block-container {
            padding: 2.5rem;
        }
    }

    @media (min-width: 1024px) {
        .main .block-container {
            padding: 3rem;
        }
    }

    .main-header {
        background: linear-gradient(135deg, #025e9b 0%, #4da1d9 100%);
        padding: 2rem 1.5rem;
        border-radius: 20px;
        color: white;
        text-align: center;
        margin-bottom: 2rem;
        box-shadow: 0 8px 32px rgba(2, 94, 155, 0.3);
        border: 1px solid rgba(255, 255, 255, 0.1);
    }

    /* Responsive header padding */
    @media (min-width: 768px) {
        .main-header {
            padding: 2.5rem;
        }
    }

    @media (min-width: 1024px) {
        .main-header {
            padding: 3rem;
        }
    }

    /* Responsive header text */
    .main-header h1 {
        font-size: 1.8rem;
        margin-bottom: 0.5rem;
    }

    .main-header p {
        font-size: 1rem;
        margin: 0;
        opacity: 0.9;
    }

    @media (min-width: 768px) {
        .main-header h1 {
            font-size: 2.2rem;
        }
        
        .main-header p {
            font-size: 1.1rem;
        }
    }

    @media (min-width: 1024px) {
        .main-header h1 {
            font-size: 2.5rem;
        }
        
        .main-header p {
            font-size: 1.2rem;
        }
    }

    /* Card Styles */
    .step-card {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 15px;
        padding: 1.5rem;
        margin: 1.5rem 0;
        backdrop-filter: blur(10px);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
        transition: all 0.3s ease;
    }

    /* Responsive card padding */
    @media (min-width: 768px) {
        .step-card {
            padding: 2rem;
            margin: 2rem 0;
        }
    }

    .step-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.2);
    }

    .step-title {
        color: #4da1d9;
        font-size: 1.3rem;
        font-weight: 600;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    /* Responsive step title */
    @media (min-width: 768px) {
        .step-title {
            font-size: 1.5rem;
        }
    }

    /* Form Styles */
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea,
    .stSelectbox > div > div > div,
    .stMultiselect > div > div > div {
        background-color: rgba(255, 255, 255, 0.05) !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
        border-radius: 10px !important;
        color: #ffffff !important;
        backdrop-filter: blur(10px) !important;
    }

    .stTextInput > div > div > input:focus,
    .stTextArea > div > div > textarea:focus,
    .stSelectbox > div > div > div:focus,
    .stMultiselect > div > div > div:focus {
        border-color: #4da1d9 !important;
        box-shadow: 0 0 0 2px rgba(77, 161, 217, 0.2) !important;
    }

    .stTextInput > label,
    .stTextArea > label,
    .stSelectbox > label,
    .stMultiselect > label,
    .stNumberInput > label,
    .stRadio > label {
        color: #ffffff !important;
        font-weight: 500 !important;
    }

    /* Radio button styles */
    .stRadio > div {
        background-color: rgba(255, 255, 255, 0.05) !important;
        border-radius: 10px !important;
        padding: 1rem !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
    }

    .stRadio > div > label {
        color: #ffffff !important;
        font-weight: 500 !important;
    }

    /* Button Styles */
    .stButton > button {
        background: linear-gradient(135deg, #025e9b, #4da1d9) !important;
        color: white !important;
        border-radius: 10px !important;
        border: none !important;
        padding: 0.6rem 1.5rem !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 15px rgba(2, 94, 155, 0.3) !important;
        font-size: 0.9rem !important;
        min-height: 44px !important;
    }

    /* Responsive button padding */
    @media (min-width: 768px) {
        .stButton > button {
            padding: 0.75rem 2rem !important;
            font-size: 1rem !important;
        }
    }

    .stButton > button:hover {
        background: linear-gradient(135deg, #4da1d9, #025e9b) !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 20px rgba(2, 94, 155, 0.4) !important;
    }

    .stButton > button:disabled {
        background: rgba(128, 128, 128, 0.3) !important;
        cursor: not-allowed !important;
        transform: none !important;
        box-shadow: none !important;
    }

    /* Navigation buttons */
    .nav-button {
        background: linear-gradient(135deg, #6c757d, #495057) !important;
    }

    .nav-button:hover {
        background: linear-gradient(135deg, #495057, #6c757d) !important;
    }

    /* Progress bar */
    .stProgress > div > div > div {
        background: linear-gradient(90deg, #025e9b, #4da1d9) !important;
    }

    /* Success/Error boxes */
    .success-box {
        padding: 1.2rem;
        border-radius: 15px;
        background: linear-gradient(135deg, rgba(40, 167, 69, 0.1), rgba(32, 201, 151, 0.1));
        border: 1px solid rgba(40, 167, 69, 0.3);
        color: #90ee90;
        margin: 0.8rem 0;
        backdrop-filter: blur(10px);
        font-size: 0.9rem;
    }

    /* Responsive box padding */
    @media (min-width: 768px) {
        .success-box {
            padding: 1.5rem;
            font-size: 1rem;
        }
    }

    .error-box {
        padding: 1.2rem;
        border-radius: 15px;
        background: linear-gradient(135deg, rgba(220, 53, 69, 0.1), rgba(255, 193, 7, 0.1));
        border: 1px solid rgba(220, 53, 69, 0.3);
        color: #ff6b6b;
        margin: 0.8rem 0;
        backdrop-filter: blur(10px);
        font-size: 0.9rem;
    }

    /* Responsive error box */
    @media (min-width: 768px) {
        .error-box {
            padding: 1.5rem;
            font-size: 1rem;
        }
    }

    .info-box {
        padding: 1.2rem;
        border-radius: 15px;
        background: linear-gradient(135deg, rgba(23, 162, 184, 0.1), rgba(0, 123, 255, 0.1));
        border: 1px solid rgba(23, 162, 184, 0.3);
        color: #87ceeb;
        margin: 0.8rem 0;
        backdrop-filter: blur(10px);
        font-size: 0.9rem;
    }

    /* Responsive info box */
    @media (min-width: 768px) {
        .info-box {
            padding: 1.5rem;
            font-size: 1rem;
        }
    }

    /* Validation styles */
    .field-error {
        border: 2px solid #dc3545 !important;
        box-shadow: 0 0 0 2px rgba(220, 53, 69, 0.2) !important;
    }

    .field-valid {
        border: 2px solid #28a745 !important;
        box-shadow: 0 0 0 2px rgba(40, 167, 69, 0.2) !important;
    }

    /* Sidebar styling */
    .css-1d391kg {
        background: rgba(26, 26, 46, 0.95) !important;
        backdrop-filter: blur(10px) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.1) !important;
        padding: 1rem !important;
    }

    /* Responsive sidebar padding */
    @media (min-width: 768px) {
        .css-1d391kg {
            padding: 1.5rem !important;
        }
    }

    /* Sidebar title styling */
    .css-1d391kg .stRadio > div > label {
        color: #4da1d9 !important;
        font-weight: 600 !important;
        font-size: 1.1rem !important;
        margin-bottom: 1rem !important;
    }

    /* Sidebar radio options */
    .css-1d391kg .stRadio > div > div > label {
        color: #ffffff !important;
        font-weight: 500 !important;
        padding: 0.5rem 0 !important;
        font-size: 0.95rem !important;
    }

    /* Responsive sidebar text */
    @media (min-width: 768px) {
        .css-1d391kg .stRadio > div > div > label {
            font-size: 1rem !important;
        }
    }

    /* Ensure text is visible on dark background */
    .main .block-container p,
    .main .block-container h1,
    .main .block-container h2,
    .main .block-container h3,
    .main .block-container h4,
    .main .block-container h5,
    .main .block-container h6,
    .main .block-container label,
    .main .block-container div,
    .main .block-container span {
        color: #ffffff !important;
    }

    /* Help icons */
    .help-icon {
        color: #4da1d9;
        cursor: help;
        margin-left: 0.5rem;
    }

    /* Checkbox styling */
    .stCheckbox > div > label {
        color: #ffffff !important;
        font-weight: 500 !important;
    }

    .stCheckbox > div > label::before {
        background-color: rgba(255, 255, 255, 0.1) !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
    }

    /* Number input styling */
    .stNumberInput > div > div > input {
        background-color: rgba(255, 255, 255, 0.05) !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
        border-radius: 10px !important;
        color: #ffffff !important;
    }

    /* File uploader styling */
    .stFileUploader > div > div > div {
        background-color: rgba(255, 255, 255, 0.05) !important;
        border: 2px dashed rgba(255, 255, 255, 0.2) !important;
        border-radius: 10px !important;
        color: #ffffff !important;
    }

    /* Animation for smooth transitions */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }

    .fade-in {
        animation: fadeIn 0.5s ease-in-out;
    }

    /* Review Card Styles */
    .review-card {
        background: rgba(255, 255, 255, 0.08);
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 15px;
        margin: 0.8rem 0;
        overflow: hidden;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
        backdrop-filter: blur(10px);
        transition: all 0.3s ease;
    }

    /* Responsive review card margin */
    @media (min-width: 768px) {
        .review-card {
            margin: 1rem 0;
        }
    }

    .review-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.25);
        border-color: rgba(77, 161, 217, 0.3);
    }

    .card-header {
        background: linear-gradient(135deg, rgba(2, 94, 155, 0.2), rgba(77, 161, 217, 0.2));
        padding: 0.8rem 1.2rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    }

    /* Responsive card header padding */
    @media (min-width: 768px) {
        .card-header {
            padding: 1rem 1.5rem;
        }
    }

    .card-header h4 {
        margin: 0;
        color: #4da1d9;
        font-size: 1.1rem;
        font-weight: 600;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    .card-content {
        padding: 1.5rem;
    }

    .key-value-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.5rem 0;
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    }

    .key-value-row:last-child {
        border-bottom: none;
    }

    .key-label {
        font-weight: 500;
        color: #ffffff;
        flex: 1;
    }

    .value-text {
        font-weight: 600;
        color: #4da1d9;
        text-align: right;
        flex: 1;
    }

    .value-enabled {
        font-weight: 600;
        color: #28a745;
        text-align: right;
        flex: 1;
    }

    .value-disabled {
        font-weight: 500;
        color: rgba(255, 255, 255, 0.5);
        text-align: right;
        flex: 1;
        font-style: italic;
    }

    .checklist-item {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.5rem 0;
        font-weight: 500;
    }

    .checklist-item.success {
        color: #28a745;
    }

    .checklist-item.error {
        color: #dc3545;
    }

    .warning-banner {
        background: linear-gradient(135deg, rgba(255, 193, 7, 0.1), rgba(220, 53, 69, 0.1));
        border: 1px solid rgba(255, 193, 7, 0.3);
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
        color: #ffc107;
        font-weight: 500;
        text-align: center;
    }

    .final-confirmation {
        background: linear-gradient(135deg, rgba(2, 94, 155, 0.1), rgba(77, 161, 217, 0.1));
        border: 2px solid rgba(77, 161, 217, 0.3);
        margin-top: 2rem;
    }

    .final-confirmation .card-header {
        background: linear-gradient(135deg, rgba(2, 94, 155, 0.3), rgba(77, 161, 217, 0.3));
    }

    /* Responsive design for mobile */
    @media (max-width: 768px) {
        .main .block-container {
            padding: 1rem;
            margin: 1rem;
        }

        .review-card {
            margin: 0.5rem 0;
        }

        .card-content {
            padding: 1rem;
        }

        .key-value-row {
            flex-direction: column;
            align-items: flex-start;
            gap: 0.25rem;
        }

        .value-text,
        .value-enabled,
        .value-disabled {
            text-align: left;
        }
    }

    /* Additional responsive improvements */
    @media (max-width: 767px) {
        /* Stack columns vertically on mobile */
        .stColumns {
            flex-direction: column !important;
        }
        
        .stColumns > div {
            width: 100% !important;
            margin-bottom: 1rem !important;
        }

        /* Reduce margins on mobile */
        .stMarkdown {
            margin-bottom: 0.5rem !important;
        }

        /* Smaller spacing for dividers */
        .stDivider {
            margin: 1rem 0 !important;
        }
    }

    /* Better spacing for subheaders */
    .stSubheader {
        margin-top: 1.5rem !important;
        margin-bottom: 0.8rem !important;
        font-size: 1.1rem !important;
    }

    /* Responsive subheader */
    @media (min-width: 768px) {
        .stSubheader {
            font-size: 1.2rem !important;
        }
    }

    /* Improve spacing for expander */
    .stExpander {
        margin: 0.5rem 0 !important;
    }

    /* Better spacing for file uploader */
    .stFileUploader {
        margin: 0.5rem 0 1rem 0 !important;
    }

    /* Generation Mode Card Styles */
    .generation-mode-container {
        margin: 2rem 0;
    }

    .generation-mode-description {
        color: rgba(255, 255, 255, 0.9);
        font-size: 1rem;
        margin-bottom: 1.5rem;
        line-height: 1.6;
    }

    .generation-mode-cards {
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 1.5rem;
        margin: 2rem 0;
    }

    @media (max-width: 768px) {
        .generation-mode-cards {
            grid-template-columns: 1fr;
            gap: 1rem;
        }
    }

    .generation-mode-card {
        background: rgba(255, 255, 255, 0.05);
        border: 2px solid rgba(255, 255, 255, 0.2);
        border-radius: 15px;
        padding: 2rem;
        cursor: pointer;
        transition: all 0.3s ease;
        position: relative;
        backdrop-filter: blur(10px);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
        margin-bottom: 0.5rem;
    }

    .generation-mode-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.2);
        border-color: rgba(77, 161, 217, 0.4);
    }

    .generation-mode-card.selected {
        border: 2px solid #4da1d9;
        background: rgba(77, 161, 217, 0.1);
        box-shadow: 0 8px 30px rgba(77, 161, 217, 0.3);
    }

    .generation-mode-card-wrapper {
        position: relative;
        margin-bottom: 1rem;
    }

    .generation-mode-card-button {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        opacity: 0;
        cursor: pointer;
        z-index: 10;
    }

    /* Completely hide buttons for card selection */
    button[data-testid*="mode_card_"] {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        position: absolute !important;
        width: 0 !important;
        height: 0 !important;
        padding: 0 !important;
        margin: 0 !important;
        border: none !important;
        background: transparent !important;
        z-index: -1 !important;
    }

    /* Ensure card container allows absolute positioning */
    .generation-mode-card-wrapper,
    div[data-testid*="column"] > div:has(.generation-mode-card) {
        position: relative !important;
    }

    .generation-mode-card-icon {
        font-size: 3rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        justify-content: center;
        height: 60px;
        gap: 0.5rem;
    }

    .generation-mode-card-title {
        font-size: 1.3rem;
        font-weight: 600;
        color: #ffffff;
        margin-bottom: 0.75rem;
    }

    .generation-mode-card-description {
        font-size: 0.95rem;
        color: rgba(255, 255, 255, 0.8);
        line-height: 1.5;
    }

    .generation-mode-card-checkmark {
        position: absolute;
        top: 1rem;
        right: 1rem;
        font-size: 1.5rem;
        color: #4da1d9;
        display: none;
    }

    .generation-mode-card.selected .generation-mode-card-checkmark {
        display: block;
    }

</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'course_data' not in st.session_state:
    st.session_state.course_data = None
if 'generation_in_progress' not in st.session_state:
    st.session_state.generation_in_progress = False
if 'generation_error' not in st.session_state:
    st.session_state.generation_error = False
if 'generation_error_message' not in st.session_state:
    st.session_state.generation_error_message = ""
if 'progress' not in st.session_state:
    st.session_state.progress = 0
if 'progress_message' not in st.session_state:
    st.session_state.progress_message = ""
if 'show_duplicate_progress' not in st.session_state:
    st.session_state.show_duplicate_progress = False

# Step-by-step wizard session state
if 'current_step' not in st.session_state:
    st.session_state.current_step = 1
if 'max_completed_step' not in st.session_state:
    st.session_state.max_completed_step = 0

# Form data session state
if 'generation_mode' not in st.session_state:
    st.session_state.generation_mode = None
if 'course_title' not in st.session_state:
    st.session_state.course_title = ""
if 'target_audience' not in st.session_state:
    st.session_state.target_audience = ""
if 'institute' not in st.session_state:
    st.session_state.institute = ""
if 'relevant_laws' not in st.session_state:
    st.session_state.relevant_laws = ""
if 'tone' not in st.session_state:
    st.session_state.tone = []
if 'num_modules' not in st.session_state:
    st.session_state.num_modules = 4
if 'add_flashcards' not in st.session_state:
    st.session_state.add_flashcards = False
if 'num_flashcards' not in st.session_state:
    st.session_state.num_flashcards = 10
if 'add_quizzes' not in st.session_state:
    st.session_state.add_quizzes = False
if 'num_quiz_questions' not in st.session_state:
    st.session_state.num_quiz_questions = 10
if 'difficulty' not in st.session_state:
    st.session_state.difficulty = "Medium"
if 'course_level' not in st.session_state:
    st.session_state.course_level = "Intermediate"
if 'generate_outline_only' not in st.session_state:
    st.session_state.generate_outline_only = False
if 'accent' not in st.session_state:
    st.session_state.accent = "American"
if 'voice_gender' not in st.session_state:
    st.session_state.voice_gender = "Male"
if 'speech_speed' not in st.session_state:
    st.session_state.speech_speed = 1.0
if 'include_audio' not in st.session_state:
    st.session_state.include_audio = True
if 'image_style' not in st.session_state:
    st.session_state.image_style = "Realistic"
if 'uploaded_files' not in st.session_state:
    st.session_state.uploaded_files = None
if 'existing_course_data' not in st.session_state:
    st.session_state.existing_course_data = None

# Validation state
if 'validation_errors' not in st.session_state:
    st.session_state.validation_errors = {}

# Initialize form input session state for persistence across tabs
if 'form_course_title' not in st.session_state:
    st.session_state.form_course_title = ""
if 'form_target_audience' not in st.session_state:
    st.session_state.form_target_audience = ""
if 'form_institute' not in st.session_state:
    st.session_state.form_institute = ""
if 'form_relevant_laws' not in st.session_state:
    st.session_state.form_relevant_laws = ""
if 'form_tone' not in st.session_state:
    st.session_state.form_tone = []
if 'uploaded_files_processed' not in st.session_state:
    st.session_state.uploaded_files_processed = None

# Initialize services
@st.cache_resource
def get_course_generator():
    return CourseGenerator()

# Step definitions
STEPS = [
    {"id": 1, "title": "Generation Mode", "icon": "🎯"},
    {"id": 2, "title": "Course Information", "icon": "📝"},
    {"id": 3, "title": "Content Options", "icon": "⚙️"},
    {"id": 4, "title": "Audio & Media", "icon": "🎵"},
    {"id": 5, "title": "Review & Confirm", "icon": "✅"}
]

def render_stepper():
    """Render the step progress indicator"""
    st.markdown('<div class="stepper-container">', unsafe_allow_html=True)
    st.markdown('<div class="stepper-line"></div>', unsafe_allow_html=True)

    cols = st.columns(len(STEPS))
    for i, step in enumerate(STEPS):
        with cols[i]:
            step_class = "step"
            if step["id"] == st.session_state.current_step:
                step_class += " active"
            elif step["id"] <= st.session_state.max_completed_step:
                step_class += " completed"

            st.markdown(f'''
            <div class="{step_class}">
                {step["icon"]}
            </div>
            <div class="step-label">{step["title"]}</div>
            ''', unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

def validate_step(step_id):
    """Validate the current step and return errors"""
    errors = {}

    if step_id == 1:  # Generation Mode
        if not st.session_state.generation_mode:
            errors["generation_mode"] = "Please select a generation mode"

    elif step_id == 2:  # Course Information
        if not st.session_state.course_title.strip():
            errors["course_title"] = "Course title is required"
        if not st.session_state.target_audience.strip():
            errors["target_audience"] = "Target audience is required"
        if not st.session_state.institute.strip():
            errors["institute"] = "Institute/Organization is required"
        if not st.session_state.relevant_laws.strip():
            errors["relevant_laws"] = "Relevant laws/guidelines are required"
        if not st.session_state.tone:
            errors["tone"] = "At least one tone must be selected"

    elif step_id == 5:  # Review & Confirm
        # Check confirmation checkbox
        if not st.session_state.get('confirm_generation', False):
            errors["confirm_generation"] = "Please check the confirmation box to proceed with generation"

        # Also validate that all required fields are still valid
        if not st.session_state.course_title.strip():
            errors["course_title"] = "Course title is required"
        if not st.session_state.target_audience.strip():
            errors["target_audience"] = "Target audience is required"
        if not st.session_state.institute.strip():
            errors["institute"] = "Institute/Organization is required"
        if not st.session_state.relevant_laws.strip():
            errors["relevant_laws"] = "Relevant laws/guidelines are required"
        if not st.session_state.tone:
            errors["tone"] = "At least one tone must be selected"
        if not (1 <= st.session_state.num_modules <= 10):
            errors["num_modules"] = "Module count must be between 1 and 10"

    return errors

def can_proceed_to_step(target_step):
    """Check if user can navigate to target step"""
    if target_step <= st.session_state.max_completed_step + 1:
        return True
    return False

def navigate_to_step(step_id):
    """Navigate to a specific step with validation"""
    if step_id < 1 or step_id > len(STEPS):
        return

    # Validate current step before allowing navigation forward
    if step_id > st.session_state.current_step:
        current_errors = validate_step(st.session_state.current_step)
        if current_errors:
            st.session_state.validation_errors = current_errors
            st.error("Please fix the validation errors before proceeding.")
            return

        # Mark current step as completed
        st.session_state.max_completed_step = max(st.session_state.max_completed_step, st.session_state.current_step)

    # Allow navigation to completed steps or next step
    if can_proceed_to_step(step_id):
        st.session_state.current_step = step_id
        st.session_state.validation_errors = {}
        st.rerun()

def render_navigation_buttons():
    """Render Previous/Next navigation buttons"""
    col1, col2, col3 = st.columns([1, 2, 1])

    with col1:
        if st.session_state.current_step > 1:
            if st.button("⬅️ Previous", key="prev_btn", use_container_width=True):
                navigate_to_step(st.session_state.current_step - 1)

    with col3:
        if st.session_state.current_step < len(STEPS):
            # Validate current step before allowing next
            current_errors = validate_step(st.session_state.current_step)
            disabled = bool(current_errors)

            if st.button("Next ➡️", key="next_btn", use_container_width=True, disabled=disabled):
                navigate_to_step(st.session_state.current_step + 1)
        else:
            # Final step - Generate button
            current_errors = validate_step(st.session_state.current_step)
            disabled = bool(current_errors)

            if st.button("🚀 Generate Course", key="generate_btn", use_container_width=True,
                        disabled=disabled, type="primary"):
                start_generation()

def start_generation():
    """Start the course generation process"""
    if st.session_state.generation_in_progress:
        st.warning("Generation is already in progress. Please wait...")
        return

    st.session_state.generation_in_progress = True

    # Prepare user input from session state
    user_input = {
        "courseTitle": st.session_state.course_title,
        "targetAudience": st.session_state.target_audience,
        "institute": st.session_state.institute,
        "relevantLaws": st.session_state.relevant_laws,
        "tone": ", ".join(st.session_state.tone) if st.session_state.tone else "Professional",
        "numModules": st.session_state.num_modules,
        "courseLevel": st.session_state.course_level,
        "generationType": st.session_state.generation_mode.lower().replace(" ", "_") if st.session_state.generation_mode else "start_from_scratch",
        "audioOptions": {
            "accent": st.session_state.accent.lower(),
            "gender": st.session_state.voice_gender.lower(),
            "speed": st.session_state.speech_speed
        },
        "includeAudio": st.session_state.include_audio,
        "addFlashcards": st.session_state.add_flashcards,
        "numFlashcards": st.session_state.num_flashcards if st.session_state.add_flashcards else 0,
        "addQuizzes": st.session_state.add_quizzes,
        "numQuizQuestions": st.session_state.num_quiz_questions if st.session_state.add_quizzes else 0,
        "difficulty": st.session_state.difficulty,
        "generateOutlineOnly": st.session_state.generate_outline_only,
        "imageStyle": st.session_state.image_style,
        "processedDocuments": st.session_state.uploaded_files_processed,
        "userId": "streamlit_user",
        "existingCourseData": st.session_state.existing_course_data,
    }

    # Progress container
    progress_container = st.container()

    with progress_container:
        progress_bar = st.progress(0)
        status_text = st.empty()

        # Async progress callback
        async def progress_callback(progress, message):
            progress_bar.progress(progress / 100)
            status_text.text(f"📊 {message} ({progress}%)")
            st.session_state.progress = progress
            st.session_state.progress_message = message

        # Generate course
        try:
            generator = get_course_generator()

            # Run async generation
            course_data = asyncio.run(
                generator.generate_course(user_input, progress_callback)
            )

            st.session_state.course_data = course_data
            st.session_state.generation_in_progress = False
            st.session_state.show_duplicate_progress = False
            st.session_state.just_generated = True
            
            # Save course to history
            save_course_to_history(course_data)

            # Success will be shown in the download section
            st.rerun()

        except Exception as e:
            st.session_state.generation_in_progress = False
            st.session_state.generation_error = True
            st.session_state.generation_error_message = str(e)
            st.error(f"❌ Generation failed: {e}")
            logger.error(f"Course generation error: {e}", exc_info=True)


def save_course_to_history(course_data: Dict[str, Any]):
    """Save course to browser history using JSON file"""
    try:
        import json
        from datetime import datetime
        
        # Extract course info
        course_title = 'Unknown'
        if course_data.get('course') and isinstance(course_data['course'], dict):
            course_title = course_data['course'].get('title', 'Unknown')
        elif course_data.get('courseTitle'):
            course_title = course_data['courseTitle']
        elif course_data.get('title'):
            course_title = course_data['title']
        
        course_id = course_data.get('course', {}).get('id', f"course-{int(time.time())}")
        
        # Create history entry
        history_entry = {
            'id': course_id,
            'title': course_title,
            'created_at': datetime.now().isoformat(),
            'modules': len(course_data.get('modules', [])),
            'has_quiz': 'quiz' in course_data,
            'has_flashcards': any(
                mod.get('flashcards') for mod in course_data.get('modules', [])
            ),
            'course_level': course_data.get('metadata', {}).get('user_input', {}).get('courseLevel'),
            'description': course_data.get('course', {}).get('description', '')[:100] if isinstance(course_data.get('course'), dict) else ''
        }
        
        # Get existing history from session
        if 'course_history' not in st.session_state:
            st.session_state.course_history = []
        
        # Add to history (check if already exists to avoid duplicates)
        existing_ids = [h.get('id') for h in st.session_state.course_history]
        if course_id not in existing_ids:
            st.session_state.course_history.insert(0, history_entry)
        
        # Save to browser storage via JSON file
        history_file = UPLOADS_DIR / "course_history.json"
        history_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(st.session_state.course_history, f, indent=2, default=str)
        
        log_activity("Course saved to history", {
            "course_id": course_id,
            "course_title": course_title,
            "timestamp": datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error saving course to history: {e}", exc_info=True)


def load_course_history():
    """Load course history from JSON file"""
    try:
        import json
        
        history_file = UPLOADS_DIR / "course_history.json"
        
        if history_file.exists():
            with open(history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
                st.session_state.course_history = history
                return history
        else:
            st.session_state.course_history = []
            return []
    except Exception as e:
        logger.error(f"Error loading course history: {e}", exc_info=True)
        st.session_state.course_history = []
        return []


def show_course_history_page():
    """Display course history"""
    st.header("📚 Course History")
    
    # Load history
    if 'course_history' not in st.session_state:
        load_course_history()
    
    history = st.session_state.course_history or []
    
    if not history:
        st.info("📭 No courses in history yet. Generate your first course to see it here!")
        st.markdown("""
        **How to use Course History:**
        - Generate courses using the "Course Generation" tab
        - All generated courses will appear here automatically
        - Reload the page or close the browser - your courses will still be here!
        - View, download, or load any previous course
        """)
        return
    
    st.markdown(f"**Total Courses:** {len(history)}")
    
    # Display history in a tabular format
    cols = st.columns([2, 1, 1, 1, 1])
    with cols[0]:
        st.markdown("**Course Title**")
    with cols[1]:
        st.markdown("**Modules**")
    with cols[2]:
        st.markdown("**Features**")
    with cols[3]:
        st.markdown("**Created**")
    with cols[4]:
        st.markdown("**Actions**")
    
    st.divider()
    
    for idx, course in enumerate(history):
        cols = st.columns([2, 1, 1, 1, 1])
        
        with cols[0]:
            st.write(f"📖 **{course.get('title', 'Unknown')}**")
            if course.get('description'):
                st.caption(course['description'])
        
        with cols[1]:
            modules = course.get('modules', 0)
            st.write(f"**{modules}**")
        
        with cols[2]:
            features = []
            if course.get('has_quiz'):
                features.append("📝 Quiz")
            if course.get('has_flashcards'):
                features.append("🎴 Cards")
            if course.get('course_level'):
                features.append(course.get('course_level'))
            if features:
                st.write(", ".join(features))
            else:
                st.write("-")
        
        with cols[3]:
            from datetime import datetime
            try:
                created_date = datetime.fromisoformat(course.get('created_at', ''))
                st.write(created_date.strftime("%b %d, %Y"))
            except:
                st.write("-")
        
        with cols[4]:
            if st.button("📖 View", key=f"view_{course['id']}", use_container_width=True):
                # Try to load the course from output directory
                course_id = course['id']
                output_path = OUTPUT_DIR / course_id
                course_json = output_path / "course.json"
                
                if course_json.exists():
                    try:
                        import json
                        with open(course_json, 'r', encoding='utf-8') as f:
                            loaded_course = json.load(f)
                            st.session_state.course_data = loaded_course
                            st.success(f"✅ Loaded: {course['title']}")
                            st.balloons()
                    except Exception as e:
                        st.error(f"❌ Could not load course: {e}")
                else:
                    st.warning(f"⚠️ Course files not found. The course may have been deleted.")
    
    st.divider()
    st.markdown("### 📊 History Statistics")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Total Courses", len(history))
    
    with col2:
        total_modules = sum(c.get('modules', 0) for c in history)
        st.metric("Total Modules", total_modules)
    
    with col3:
        courses_with_quiz = sum(1 for c in history if c.get('has_quiz'))
        st.metric("Courses with Quiz", courses_with_quiz)
    
    st.markdown("---")
    
    if st.button("🗑️ Clear History", use_container_width=True, type="secondary"):
        st.session_state.course_history = []
        history_file = UPLOADS_DIR / "course_history.json"
        if history_file.exists():
            history_file.unlink()
        st.success("✅ History cleared!")
        st.rerun()


# Initialize course history from persistent storage after functions are defined
if 'course_history' not in st.session_state:
    load_course_history()


def main():
    """Main Streamlit application"""

    # Log app startup
    try:
        log_activity("Streamlit app started", {
            "timestamp": datetime.now().isoformat(),
            "page": "main"
        })
        logger.info(f"Application accessed at {datetime.now().isoformat()}")
    except Exception as e:
        logger.error(f"Failed to log app startup: {e}", exc_info=True)

    # Header
    st.markdown('<div class="main-header"><h1>📚 AI Course Generation System</h1><p>Generate compliant, interactive courses with AI</p></div>', unsafe_allow_html=True)

    # Sidebar for navigation
    with st.sidebar:
        st.title("Navigation")
        page = st.radio(
            "Select Page",
            ["Course Generation", "View Generated Course", "Upload Images", "History", "Settings"]
        )

    if page == "Course Generation":
        show_course_generation_wizard()
    elif page == "View Generated Course":
        show_course_viewer_page()
    elif page == "Upload Images":
        show_upload_images_page()
    elif page == "History":
        show_course_history_page()
    elif page == "Settings":
        show_settings_page()

def show_course_generation_wizard():
    """Step-by-step course generation wizard"""

    # Show generation progress if currently generating
    if st.session_state.generation_in_progress:
        show_generation_progress()
        return

    # Show download option if course already exists and generation is not in progress
    if st.session_state.course_data is not None:
        course_data = st.session_state.course_data

        # Show special success message if generation just completed
        if st.session_state.get('just_generated', False):
            st.success("✅ **Course generated successfully!**")
            st.balloons()
            st.session_state.just_generated = False

        # Check if this is outline-only or quiz-only
        is_outline_only = 'outline' in course_data and 'modules' not in course_data
        is_quiz_only = 'quiz' in course_data and 'modules' not in course_data

        if is_outline_only:
            st.success("✅ **Course outline already generated!** You can generate the full course below.")

            outline = course_data.get('outline', {})
            with st.expander("📋 Course Outline", expanded=False):
                course_title = outline.get('courseTitle', 'Unknown')
                st.write(f"**Course Title:** {course_title}")

                modules = outline.get('modules', [])
                if modules:
                    st.write(f"**Modules:** {len(modules)}")
                    st.write("**Module Structure:**")
                    for module in modules:
                        module_num = module.get('moduleNumber', '?')
                        module_title = module.get('moduleTitle', 'Untitled')
                        st.write(f"  {module_num}. {module_title}")

                if 'metadata' in course_data:
                    st.write(f"**Generation Time:** {course_data['metadata'].get('generation_duration', 0):.2f} seconds")

            st.info("💡 **Next Steps:** Uncheck 'Generate outline only' and click 'Generate Course' to create the full course with content, images, audio, and quiz.")

        elif is_quiz_only:
            st.success("✅ **Quiz already generated!** You can view it in the 'View Generated Course' page.")

            quiz = course_data.get('quiz', {})
            with st.expander("📋 Quiz Summary", expanded=False):
                questions = quiz.get('questions', [])
                st.write(f"**Quiz Questions:** {len(questions)}")
                if 'metadata' in course_data:
                    st.write(f"**Generation Time:** {course_data['metadata'].get('generation_duration', 0):.2f} seconds")

        else:
            st.success("✅ **Course already generated!** You can download it below or generate a new course.")

            with st.expander("📋 Course Summary", expanded=False):
                course_title = 'Unknown'
                if course_data.get('course') and isinstance(course_data['course'], dict):
                    course_title = course_data['course'].get('title', 'Unknown')
                elif course_data.get('courseTitle'):
                    course_title = course_data['courseTitle']
                elif course_data.get('title'):
                    course_title = course_data['title']

                st.write(f"**Course Title:** {course_title}")

                # Safely check for modules
                modules = course_data.get('modules', [])
                if modules:
                    st.write(f"**Modules:** {len(modules)}")
                else:
                    st.write("**Modules:** Not yet generated (document content only)")

                quiz = course_data.get('quiz', {})
                if quiz:
                    questions = quiz.get('questions', [])
                    if questions:
                        st.write(f"**Quiz Questions:** {len(questions)}")

                if 'metadata' in course_data:
                    st.write(f"**Generation Time:** {course_data['metadata'].get('generation_duration', 0):.2f} seconds")

            # Download button (only for full courses)
            st.subheader("📥 Download Course")
            download_xapi_package(course_data)

        st.divider()
        st.markdown("### 🔄 Generate New Course")
        st.info("Fill out the form below to generate a new course, or continue editing the existing one.")

        # Reset wizard to step 1 for new course
        if st.button("🆕 Start New Course Wizard", type="primary"):
            reset_wizard()
            st.rerun()

    # Display validation errors for current step
    if st.session_state.validation_errors:
        st.error("Please fix the following errors:")
        for field, error in st.session_state.validation_errors.items():
            st.error(f"• {error}")

    # Render current step content
    if st.session_state.current_step == 1:
        render_step_1()
    elif st.session_state.current_step == 2:
        render_step_2()
    elif st.session_state.current_step == 3:
        render_step_3()
    elif st.session_state.current_step == 4:
        render_step_4()
    elif st.session_state.current_step == 5:
        render_step_5()

    # Render navigation buttons
    render_navigation_buttons()

def reset_wizard():
    """Reset the wizard to initial state"""
    st.session_state.current_step = 1
    st.session_state.max_completed_step = 0
    st.session_state.generation_mode = None
    st.session_state.course_title = ""
    st.session_state.target_audience = ""
    st.session_state.institute = ""
    st.session_state.relevant_laws = ""
    st.session_state.tone = []
    st.session_state.num_modules = 4
    st.session_state.add_flashcards = False
    st.session_state.num_flashcards = 10
    st.session_state.add_quizzes = False
    st.session_state.num_quiz_questions = 10
    st.session_state.difficulty = "Medium"
    st.session_state.generate_outline_only = False
    st.session_state.accent = "American"
    st.session_state.voice_gender = "Male"
    st.session_state.speech_speed = 1.0
    st.session_state.image_style = "Realistic"
    st.session_state.uploaded_files = None
    st.session_state.existing_course_data = None
    st.session_state.validation_errors = {}
    st.session_state.confirm_generation = False

def render_step_1():
    """Step 1: Generation Mode"""
    st.markdown('<div class="step-card fade-in">', unsafe_allow_html=True)
    st.markdown('<h2 class="step-title">🎯 STEP 1: GENERATION MODE</h2>', unsafe_allow_html=True)
    
    # Description text
    st.markdown(
        '<p class="generation-mode-description">Choose how you want to generate your course. Select the option that best fits your needs.</p>',
        unsafe_allow_html=True
    )

    # Generation mode options
    generation_modes = [
        {
            "value": "Start from Scratch",
            "title": "Start from Scratch",
            "description": "Create a completely new course from scratch using AI-powered content generation.",
            "icon": '<span style="font-size: 2.5rem;">✨</span><span style="font-size: 1.8rem; margin-left: 0.3rem;">⭐</span>'  # Two sparkle stars
        },
        {
            "value": "Regenerate Existing Course",
            "title": "Regenerate Existing Course",
            "description": "Regenerate an existing course with updated content, maintaining the same structure.",
            "icon": "🔄"  # Refresh icon
        },
        {
            "value": "Edit Generated Course",
            "title": "Edit Generated Course",
            "description": "Edit and modify an existing generated course with new requirements or changes.",
            "icon": "✏️"  # Pencil icon
        },
        {
            "value": "Upload Documents",
            "title": "Upload Documents",
            "description": "Upload documents (PDF, DOCX, PPTX) to generate a course based on your content.",
            "icon": "📄"  # Document icon
        }
    ]

    # Initialize generation_mode if not set
    if st.session_state.generation_mode is None:
        st.session_state.generation_mode = "Start from Scratch"

    # Card-based selection
    cols = st.columns(2)
    for idx, mode in enumerate(generation_modes):
        col_idx = idx % 2
        with cols[col_idx]:
            is_selected = st.session_state.generation_mode == mode["value"]
            selected_class = "selected" if is_selected else ""
            
            # Create card using container
            with st.container():
                # Card HTML with clickable wrapper
                card_html = f'''
                <div style="position: relative;">
                    <div class="generation-mode-card {selected_class}" id="card_{mode['value'].replace(' ', '_')}" style="position: relative; z-index: 1; cursor: pointer;">
                        <div class="generation-mode-card-checkmark">✓</div>
                        <div class="generation-mode-card-icon">{mode["icon"]}</div>
                        <div class="generation-mode-card-title">{mode["title"]}</div>
                        <div class="generation-mode-card-description">{mode["description"]}</div>
                    </div>
                </div>
                '''
                st.markdown(card_html, unsafe_allow_html=True)
                
                # Hidden button to trigger selection (completely hidden)
                if st.button(
                    " ",
                    key=f"mode_card_{mode['value'].replace(' ', '_')}",
                    use_container_width=True,
                    type="primary" if is_selected else "secondary"
                ):
                    st.session_state.generation_mode = mode["value"]
                    st.rerun()
                
                # JavaScript to make card clickable and hide button
                st.markdown(f'''
                <script>
                setTimeout(function() {{
                    const card = document.getElementById('card_{mode['value'].replace(' ', '_')}');
                    const buttons = document.querySelectorAll('button');
                    let targetButton = null;
                    buttons.forEach(btn => {{
                        if (btn.getAttribute('data-testid') && btn.getAttribute('data-testid').includes('mode_card_{mode['value'].replace(' ', '_')}')) {{
                            targetButton = btn;
                            // Completely hide the button
                            if (targetButton) {{
                                targetButton.style.display = 'none';
                                targetButton.style.visibility = 'hidden';
                                targetButton.style.opacity = '0';
                                targetButton.style.position = 'absolute';
                                targetButton.style.width = '0';
                                targetButton.style.height = '0';
                                targetButton.style.padding = '0';
                                targetButton.style.margin = '0';
                            }}
                        }}
                    }});
                    if (card && targetButton) {{
                        card.style.cursor = 'pointer';
                        card.addEventListener('click', function(e) {{
                            e.preventDefault();
                            e.stopPropagation();
                            targetButton.click();
                        }});
                    }}
                }}, 100);
                </script>
                ''', unsafe_allow_html=True)

    # Handle file uploads for relevant modes
    if st.session_state.generation_mode in ["Regenerate Existing Course", "Edit Generated Course", "Upload Documents"]:
        st.markdown("### 📁 Upload Files")
        st.info("Please upload the required files for this generation mode.")

        uploaded_files = st.file_uploader(
            "Select files",
            type=['json', 'doc', 'docx', 'pdf', 'pptx', 'zip', 'mp3', 'wav', 'm4a', 'ogg', 'flac', 'aac'],
            accept_multiple_files=True,
            help="Upload course files and supporting documents"
        )

        if uploaded_files:
            st.session_state.uploaded_files = uploaded_files

            # Process uploaded files
            course_loader = CourseLoader()
            processor = DocumentProcessor()

            course_files = []
            additional_files = []

            for uploaded_file in uploaded_files:
                ext = Path(uploaded_file.name).suffix.lower().lstrip('.')
                if ext in ['json', 'doc', 'docx', 'pdf', 'pptx', 'zip']:
                    course_files.append(uploaded_file)
                else:
                    additional_files.append(uploaded_file)

            # Load course data if course files exist
            if course_files:
                try:
                    primary_course_file = course_files[0]
                    temp_path = UPLOADS_DIR / primary_course_file.name
                    temp_path.parent.mkdir(parents=True, exist_ok=True)

                    with open(temp_path, "wb") as f:
                        f.write(primary_course_file.getbuffer())

                    existing_course_data = course_loader.load_course(temp_path)
                    if existing_course_data:
                        st.session_state.existing_course_data = existing_course_data
                        st.success(f"✅ Course loaded: {existing_course_data.get('courseTitle', 'Unknown')}")
                except Exception as e:
                    st.error(f"Error loading course: {e}")

            # Process additional files
            if additional_files:
                try:
                    all_content = []
                    for add_file in additional_files:
                        temp_path = UPLOADS_DIR / add_file.name
                        temp_path.parent.mkdir(parents=True, exist_ok=True)

                        with open(temp_path, "wb") as f:
                            f.write(add_file.getbuffer())

                        result = processor.process_document(temp_path)
                        all_content.append(result["content"])

                    processed_content = "\n\n---\n\n".join(all_content)
                    st.session_state.uploaded_files_processed = processed_content
                    st.success(f"✅ Processed {len(additional_files)} additional file(s)")
                except Exception as e:
                    st.warning(f"Could not process some files: {e}")

    st.markdown('</div>', unsafe_allow_html=True)

def render_step_2():
    """Step 2: Course Information"""
    st.markdown('<div class="step-card fade-in">', unsafe_allow_html=True)
    st.markdown('<h2 class="step-title">📝 STEP 2: COURSE INFORMATION</h2>', unsafe_allow_html=True)
    st.markdown("*All fields are required*")

    # Pre-fill from existing course if available
    if st.session_state.existing_course_data and st.session_state.generation_mode in ["Regenerate Existing Course", "Edit Generated Course"]:
        course_data = st.session_state.existing_course_data
        default_title = ""
        if course_data.get('course'):
            default_title = course_data['course'].get('title', '')
        elif course_data.get('courseTitle'):
            default_title = course_data['courseTitle']
        elif course_data.get('title'):
            default_title = course_data['title']

        if not st.session_state.course_title and default_title:
            st.session_state.course_title = default_title

    col1, col2 = st.columns(2)

    with col1:
        course_title = st.text_input(
            "Course Title *",
            value=st.session_state.course_title,
            placeholder="e.g., Introduction to Data Privacy",
            help="Enter a descriptive title for your course"
        )
        st.session_state.course_title = course_title

        target_audience = st.text_input(
            "Target Audience *",
            value=st.session_state.target_audience,
            placeholder="e.g., Healthcare professionals, Students",
            help="Who will be taking this course?"
        )
        st.session_state.target_audience = target_audience

        institute = st.text_input(
            "Institute/Organization *",
            value=st.session_state.institute,
            placeholder="e.g., ABC Healthcare, XYZ University",
            help="Name of the organization providing this course"
        )
        st.session_state.institute = institute

    with col2:
        relevant_laws = st.text_area(
            "Relevant Laws/Guidelines *",
            value=st.session_state.relevant_laws,
            placeholder="e.g., HIPAA, GDPR, US Federal Guidelines",
            help="List relevant laws or guidelines to be integrated",
            height=100
        )
        st.session_state.relevant_laws = relevant_laws

        tone = st.multiselect(
            "Tone *",
            ["Professional", "Conversational", "Formal", "Friendly", "Fun", "Academic", "Casual", "Enthusiastic"],
            default=st.session_state.tone,
            help="Select one or more tones for course delivery"
        )
        st.session_state.tone = tone

        num_modules = st.number_input(
            "Number of Modules *",
            min_value=1,
            max_value=10,
            value=st.session_state.num_modules,
            step=1,
            help="Select how many modules you want (recommended: 4-5)"
        )
        st.session_state.num_modules = num_modules

        # Difficulty / Course Level selection
        level_index_map = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}
        default_level_index = level_index_map.get(st.session_state.course_level, 1)
        course_level = st.radio(
            "Difficulty Level *",
            ["Beginner", "Intermediate", "Advanced"],
            index=default_level_index,
            help="Select the overall difficulty level for this course"
        )
        st.session_state.course_level = course_level

    st.markdown('</div>', unsafe_allow_html=True)

def render_step_3():
    """Step 3: Content Options"""
    st.markdown('<div class="step-card fade-in">', unsafe_allow_html=True)
    st.markdown('<h2 class="step-title">⚙️ STEP 3: CONTENT OPTIONS</h2>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Interactive Elements")

        add_flashcards = st.checkbox(
            "Add Flashcards",
            value=st.session_state.add_flashcards,
            help="Generate flashcards for key concepts"
        )
        st.session_state.add_flashcards = add_flashcards

        if add_flashcards:
            num_flashcards = st.number_input(
                "Number of Flashcards",
                min_value=5,
                max_value=50,
                value=st.session_state.num_flashcards,
                step=5,
                help="How many flashcards to generate"
            )
            st.session_state.num_flashcards = num_flashcards

        add_quizzes = st.checkbox(
            "Add Quizzes",
            value=st.session_state.add_quizzes,
            help="Generate a final quiz for the course"
        )
        st.session_state.add_quizzes = add_quizzes

        if add_quizzes:
            num_quiz_questions = st.number_input(
                "Number of Quiz Questions",
                min_value=5,
                max_value=50,
                value=st.session_state.num_quiz_questions,
                step=5,
                help="How many quiz questions to generate"
            )
            st.session_state.num_quiz_questions = num_quiz_questions

            difficulty = st.selectbox(
                "Quiz Difficulty",
                ["Easy", "Medium", "Hard"],
                index=["Easy", "Medium", "Hard"].index(st.session_state.difficulty) if st.session_state.difficulty in ["Easy", "Medium", "Hard"] else 1,
                help="Select the difficulty level for quiz questions"
            )
            st.session_state.difficulty = difficulty

    with col2:
        st.markdown("### Generation Options")

        generate_outline_only = st.checkbox(
            "Generate Outline Only",
            value=st.session_state.generate_outline_only,
            help="Create only the course outline, then generate full content later"
        )
        st.session_state.generate_outline_only = generate_outline_only

        if generate_outline_only:
            st.info("💡 You'll be able to generate the full course content from the outline later.")

    st.markdown('</div>', unsafe_allow_html=True)

def render_step_4():
    """Step 4: Audio & Media"""
    st.markdown('<div class="step-card fade-in">', unsafe_allow_html=True)
    st.markdown('<h2 class="step-title">🎵 STEP 4: AUDIO & MEDIA</h2>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Audio Settings")

        accent = st.selectbox(
            "Voice Accent",
            ["American", "British", "Indian"],
            index=["American", "British", "Indian"].index(st.session_state.accent) if st.session_state.accent in ["American", "British", "Indian"] else 0,
            help="Select the accent for audio narration"
        )
        st.session_state.accent = accent

        voice_gender = st.selectbox(
            "Voice Gender",
            ["Male", "Female"],
            index=0 if st.session_state.voice_gender == "Male" else 1,
            help="Select the gender of the voice"
        )
        st.session_state.voice_gender = voice_gender

        speech_speed = st.slider(
            "Speech Speed",
            min_value=0.5,
            max_value=2.0,
            value=st.session_state.speech_speed,
            step=0.1,
            help="Adjust the speed of speech (1.0 = normal)"
        )
        st.session_state.speech_speed = speech_speed

        include_audio_choice = st.radio(
            "Include Audio for Course",
            ["With audio", "Without audio"],
            index=0 if st.session_state.include_audio else 1,
            help="Choose whether to include audio narration in the generated course"
        )
        st.session_state.include_audio = True if include_audio_choice == "With audio" else False

    with col2:
        st.markdown("### Visual Settings")

        image_style = st.selectbox(
            "Image Style",
            ["Realistic", "Cartoon", "Minimalist", "Professional", "Vibrant"],
            index=["Realistic", "Cartoon", "Minimalist", "Professional", "Vibrant"].index(st.session_state.image_style) if st.session_state.image_style in ["Realistic", "Cartoon", "Minimalist", "Professional", "Vibrant"] else 0,
            help="Select the style for generated images"
        )
        st.session_state.image_style = image_style

    # Voice Preview (only when audio included)
    if st.session_state.include_audio:
        st.markdown("### 🎧 Voice Preview")
        preview_text = st.text_input(
            "Preview Text",
            value="Hello, this is a preview of the selected voice settings for your course.",
            help="Enter text to preview the voice"
        )

        if st.button("🔊 Generate Preview", key="preview_audio_btn"):
            try:
                with st.spinner("Generating audio preview..."):
                    from services.google_tts_service import GoogleTTSService
                    google_tts_service = GoogleTTSService()

                    preview_options = {
                        "accent": accent.lower(),
                        "gender": voice_gender.lower(),
                        "speed": speech_speed
                    }

                    preview_result = google_tts_service.generate_audio(preview_text, preview_options)

                    if preview_result.get("audio_data"):
                        st.audio(preview_result["audio_data"], format="audio/mpeg")
                        st.success("✅ Preview generated successfully!")
                    else:
                        st.error("Failed to generate audio preview")
            except Exception as e:
                st.error(f"Error generating preview: {e}")
    else:
        st.info("🔕 Audio generation disabled for this course. Select 'With audio' in settings to enable narration and preview.")

    st.markdown('</div>', unsafe_allow_html=True)

def render_step_5():
    """Step 5: Review & Confirm - Redesigned card-based dashboard"""
    st.markdown('<div class="step-card fade-in">', unsafe_allow_html=True)
    st.markdown('<h2 class="step-title">✅ STEP 5: REVIEW & CONFIRM</h2>', unsafe_allow_html=True)

    st.markdown("### 📋 Course Generation Summary")
    st.markdown("Review all your settings before generating the course. Each section is organized for easy verification.")

    # Create grid layout - 2 columns on desktop, 1 on mobile
    col1, col2 = st.columns([1, 1], gap="large")

    # CARD 1: COURSE DETAILS
    with col1:
        st.markdown("""
        <div class="review-card">
            <div class="card-header">
                <h4>📚 Course Information</h4>
            </div>
            <div class="card-content">
        """, unsafe_allow_html=True)

        # Course details in key-value format
        details = [
            ("Course Title", st.session_state.course_title or "Not specified"),
            ("Target Audience", st.session_state.target_audience or "Not specified"),
            ("Institute/Organization", st.session_state.institute or "Not specified"),
            ("Relevant Laws", st.session_state.relevant_laws or "Not specified"),
            ("Tone", ", ".join(st.session_state.tone) if st.session_state.tone else "Not selected"),
            ("Difficulty Level", st.session_state.course_level or "Not specified"),
            ("Include Audio", "Yes" if st.session_state.include_audio else "No"),
            ("Number of Modules", str(st.session_state.num_modules))
        ]

        for label, value in details:
            st.markdown(f"""
            <div class="key-value-row">
                <span class="key-label">{label}:</span>
                <span class="value-text">{value}</span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("</div></div>", unsafe_allow_html=True)

    # CARD 2: CONTENT CONFIGURATION
    with col2:
        st.markdown("""
        <div class="review-card">
            <div class="card-header">
                <h4>⚙️ Content Settings</h4>
            </div>
            <div class="card-content">
        """, unsafe_allow_html=True)

        # Content settings with icons
        content_settings = [
            ("Flashcards", "Yes" if st.session_state.add_flashcards else "No", st.session_state.add_flashcards),
            ("Flashcard Count", str(st.session_state.num_flashcards) if st.session_state.add_flashcards else "N/A", st.session_state.add_flashcards),
            ("Quizzes", "Yes" if st.session_state.add_quizzes else "No", st.session_state.add_quizzes),
            ("Quiz Questions", str(st.session_state.num_quiz_questions) if st.session_state.add_quizzes else "N/A", st.session_state.add_quizzes),
            ("Difficulty", st.session_state.difficulty if st.session_state.add_quizzes else "N/A", st.session_state.add_quizzes),
            ("Outline Only", "Yes" if st.session_state.generate_outline_only else "No", st.session_state.generate_outline_only)
        ]

        for label, value, is_enabled in content_settings:
            icon = "✅" if is_enabled else "❌"
            value_class = "value-enabled" if is_enabled else "value-disabled"
            st.markdown(f"""
            <div class="key-value-row">
                <span class="key-label">{icon} {label}:</span>
                <span class="{value_class}">{value}</span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("</div></div>", unsafe_allow_html=True)

    # Second row for remaining cards
    col3, col4 = st.columns([1, 1], gap="large")

    # CARD 3: AUDIO & MEDIA
    with col3:
        st.markdown("""
        <div class="review-card">
            <div class="card-header">
                <h4>🎵 Audio & Media Settings</h4>
            </div>
            <div class="card-content">
        """, unsafe_allow_html=True)

        # Audio & Media settings
        media_settings = [
            ("Voice Accent", st.session_state.accent),
            ("Voice Gender", st.session_state.voice_gender),
            ("Speech Speed", f"{st.session_state.speech_speed}x"),
            ("Image Style", st.session_state.image_style),
            ("Generation Mode", st.session_state.generation_mode or "Not selected")
        ]

        for label, value in media_settings:
            st.markdown(f"""
            <div class="key-value-row">
                <span class="key-label">{label}:</span>
                <span class="value-text">{value}</span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("</div></div>", unsafe_allow_html=True)

    # CARD 4: COMPLIANCE STATUS
    with col4:
        st.markdown("""
        <div class="review-card">
            <div class="card-header">
                <h4>✅ Compliance Checklist</h4>
            </div>
            <div class="card-content">
        """, unsafe_allow_html=True)

        # Compliance checklist
        checklist_items = [
            ("Course title provided", bool(st.session_state.course_title.strip())),
            ("Target audience specified", bool(st.session_state.target_audience.strip())),
            ("Organization identified", bool(st.session_state.institute.strip())),
            ("Relevant laws/guidelines listed", bool(st.session_state.relevant_laws.strip())),
            ("Tone selected", bool(st.session_state.tone)),
            ("Valid module count (1-10)", 1 <= st.session_state.num_modules <= 10),
        ]

        all_checks_pass = True
        for item, status in checklist_items:
            if status:
                st.markdown(f'<div class="checklist-item success">✅ {item}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="checklist-item error">❌ {item}</div>', unsafe_allow_html=True)
                all_checks_pass = False

        if not all_checks_pass:
            st.markdown("""
            <div class="warning-banner">
                ⚠️ Please go back and fix the issues above before proceeding.
            </div>
            """, unsafe_allow_html=True)

        st.markdown("</div></div>", unsafe_allow_html=True)

    # CARD 5: FINAL CONFIRMATION
    st.markdown("""
    <div class="review-card final-confirmation">
        <div class="card-header">
            <h4>🎯 Final Confirmation</h4>
        </div>
        <div class="card-content">
    """, unsafe_allow_html=True)

    st.markdown("**Ready to generate your course?**")
    st.markdown("This will create a complete course package with content, images, audio, and assessments based on your settings above.")

    # Store confirmation checkbox in session state
    confirm_generation = st.checkbox(
        "I confirm that all information is correct and I want to generate the course",
        value=st.session_state.get('confirm_generation', False),
        help="Check this box to confirm you want to proceed with generation",
        key="confirm_generation_checkbox"
    )

    # Update session state
    st.session_state.confirm_generation = confirm_generation

    if confirm_generation and all_checks_pass:
        st.success("✅ All checks passed! Ready to generate your course.")
    elif not confirm_generation:
        st.info("ℹ️ Please check the confirmation box above to proceed.")
    elif not all_checks_pass:
        st.warning("⚠️ Please fix the compliance issues above.")

    st.markdown("</div></div>", unsafe_allow_html=True)

def show_generation_progress():
    """Show generation progress when course is being generated"""
    st.markdown('<div class="step-card fade-in">', unsafe_allow_html=True)
    st.markdown('<h2 class="step-title">🚀 GENERATING YOUR COURSE</h2>', unsafe_allow_html=True)

    st.markdown("### 📊 Generation Progress")
    st.markdown("Please wait while we create your complete course package. This may take several minutes depending on the course complexity.")

    # Progress bar and status
    progress = st.session_state.get('progress', 0)
    progress_message = st.session_state.get('progress_message', 'Initializing...')

    progress_bar = st.progress(progress / 100)
    st.markdown(f'<div class="progress-status">📊 {progress_message} ({progress}%)</div>', unsafe_allow_html=True)

    # Show estimated time remaining based on progress
    if progress > 0 and progress < 100:
        estimated_total_time = 600  # 10 minutes estimate
        elapsed_time = (progress / 100) * estimated_total_time
        remaining_time = estimated_total_time - elapsed_time
        st.info(f"⏱️ Estimated time remaining: {remaining_time:.0f} seconds")

    # Show generation details
    with st.expander("🔍 Generation Details", expanded=False):
        st.markdown("**What's happening:**")
        st.markdown("• 🤖 Generating course content with AI")
        st.markdown("• 🎨 Creating custom images for each module")
        st.markdown("• 🎵 Generating audio narration")
        st.markdown("• 📝 Creating flashcards and quizzes")
        st.markdown("• 📦 Packaging everything into downloadable format")

        if st.session_state.get('generation_error'):
            st.error(f"❌ Error: {st.session_state.get('generation_error_message', 'Unknown error')}")

    st.markdown('</div>', unsafe_allow_html=True)

def format_module_content_for_display(content):
    """Format module content structure for Streamlit display"""
    if isinstance(content, str):
        return content

    formatted_parts = []

    if isinstance(content, dict):
        # Handle sections structure
        if 'sections' in content:
            for section in content.get('sections', []):
                # Section title
                if section.get('sectionTitle'):
                    formatted_parts.append(f"### {section['sectionTitle']}")

                # Section content
                if section.get('content'):
                    formatted_parts.append(section['content'])

                # Handle concepts within sections
                if section.get('concepts'):
                    for concept in section['concepts']:
                        if concept.get('conceptTitle'):
                            formatted_parts.append(f"#### {concept['conceptTitle']}")
                        if concept.get('explanation'):
                            formatted_parts.append(concept['explanation'])
                        if concept.get('scenario') and isinstance(concept['scenario'], dict):
                            scenario = concept['scenario']
                            if scenario.get('description'):
                                formatted_parts.append(f"**Scenario:** {scenario['description']}")
                            if scenario.get('whatToDo'):
                                formatted_parts.append(f"**What to do:** {scenario['whatToDo']}")
                            if scenario.get('whyItMatters'):
                                formatted_parts.append(f"**Why it matters:** {scenario['whyItMatters']}")

                # Handle subsections
                if section.get('subsections'):
                    for subsection in section['subsections']:
                        if subsection.get('subsectionTitle'):
                            formatted_parts.append(f"#### {subsection['subsectionTitle']}")
                        if subsection.get('subsectionContent'):
                            formatted_parts.append(subsection['subsectionContent'])

        # Handle learning objectives
        if 'learningObjectives' in content:
            formatted_parts.append("**Learning Objectives:**")
            for obj in content['learningObjectives']:
                formatted_parts.append(f"• {obj}")

        # Handle key points
        if 'keyPoints' in content:
            formatted_parts.append("**Key Points:**")
            for point in content['keyPoints']:
                formatted_parts.append(f"• {point}")

        # Handle summary
        if 'summary' in content:
            formatted_parts.append("**Module Summary:**")
            formatted_parts.append(content['summary'])

    return "\n\n".join(formatted_parts) if formatted_parts else str(content)


def show_course_viewer_page():
    """View generated course with proper content, image, and audio display"""
    st.header("📖 View Generated Course")
    
    if st.session_state.course_data is None:
        st.info("ℹ️ No course generated yet. Please generate a course first.")
        return

    # Course viewer implementation would go here
    st.info("Course viewer functionality is available in the original implementation.")


def show_course_viewer_page():
    """View generated course with proper content, image, and audio display"""
    st.header("📖 View Generated Course")
    
    if st.session_state.course_data is None:
        st.info("ℹ️ No course generated yet. Please generate a course first.")
        return
    
    course_data = st.session_state.course_data
    
    # Initialize audio settings in session state for viewer
    if 'viewer_audio_accent' not in st.session_state:
        # Get from course data if available, or use defaults
        st.session_state.viewer_audio_accent = "American"
        st.session_state.viewer_audio_gender = "Male"
        st.session_state.viewer_audio_speed = 1.0
    
    # Audio Settings Panel (always accessible at the top)
    with st.expander("🔊 Audio Settings - Adjust Voice & Speed", expanded=False):
        st.markdown("**Change audio settings for all modules. Settings apply when you regenerate audio.**")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            viewer_accent = st.selectbox(
                "Accent",
                ["American", "British", "Indian"],
                index=["American", "British", "Indian"].index(st.session_state.viewer_audio_accent) if st.session_state.viewer_audio_accent in ["American", "British", "Indian"] else 0,
                help="Select voice accent",
                key="viewer_accent_select"
            )
            st.session_state.viewer_audio_accent = viewer_accent
        
        with col2:
            viewer_gender = st.selectbox(
                "Voice Gender",
                ["Male", "Female"],
                index=0 if st.session_state.viewer_audio_gender == "Male" else 1,
                help="Select voice gender",
                key="viewer_gender_select"
            )
            st.session_state.viewer_audio_gender = viewer_gender
        
        with col3:
            viewer_speed = st.slider(
                "Speed",
                min_value=0.5,
                max_value=2.0,
                value=st.session_state.viewer_audio_speed,
                step=0.1,
                help="Audio playback speed (1.0 = normal)",
                key="viewer_speed_slider"
            )
            st.session_state.viewer_audio_speed = viewer_speed
        
        # Audio preview
        preview_text_viewer = st.text_input(
            "Preview Text (optional)",
            value="Hello, this is a voice preview.",
            help="Test the selected voice settings before regenerating",
            key="viewer_preview_text"
        )
        
        col_preview_btn, col_apply_all = st.columns([1, 1])
        with col_preview_btn:
            preview_button_viewer = st.button("▶️ Preview Voice", use_container_width=True, type="secondary")
        
        with col_apply_all:
            regenerate_all_key = "regenerate_all_audio"
            if st.button("🔄 Regenerate All Module Audio", key=regenerate_all_key, use_container_width=True, type="primary"):
                # Regenerate audio for all modules
                try:
                    total_modules = len(course_data.get('modules', []))
                    if total_modules == 0:
                        st.warning("No modules found in course.")
                    else:
                        progress_bar = st.progress(0)
                        status_text = st.empty()
                        
                        from services.google_tts_service import GoogleTTSService
                        from config import OUTPUT_DIR
                        
                        google_tts_service = GoogleTTSService()
                        
                        audio_options = {
                            "accent": viewer_accent.lower(),
                            "gender": viewer_gender.lower(),
                            "speed": viewer_speed
                        }
                        
                        success_count = 0
                        for idx, module in enumerate(course_data.get('modules', []), 1):
                            module_num = module.get('moduleNumber', idx)
                            status_text.text(f"Regenerating audio for Module {module_num} ({idx}/{total_modules})...")
                            progress_bar.progress(idx / total_modules)
                            
                            try:
                                # Generate new audio
                                audio_result = google_tts_service.generate_module_audio(
                                    module.get("content", {}),
                                    audio_options
                                )
                                
                                # Save audio - handle both single file and multiple chunks
                                saved_audio_paths = []
                                
                                if audio_result.get("is_chunked") and audio_result.get("audio_chunks"):
                                    # Save each chunk separately
                                    for i, chunk_data in enumerate(audio_result["audio_chunks"], 1):
                                        chunk_filename = f"module_{module_num}_audio_chunk_{i}.mp3"
                                        chunk_output_path = OUTPUT_DIR / "assets" / chunk_filename
                                        chunk_output_path.parent.mkdir(parents=True, exist_ok=True)
                                        
                                        saved_chunk_path = google_tts_service.save_audio(
                                            chunk_data["audio_data"],
                                            chunk_output_path
                                        )
                                        if saved_chunk_path and saved_chunk_path.exists():
                                            saved_audio_paths.append(str(saved_chunk_path))
                                    
                                    if saved_audio_paths:
                                        module["audioPath"] = saved_audio_paths[0]  # Primary path
                                        module["audioPaths"] = saved_audio_paths  # All chunks
                                        module["transcript"] = audio_result.get("text", "")
                                        success_count += 1
                                else:
                                    # Single audio file
                                    audio_filename = f"module_{module_num}_audio.mp3"
                                    audio_output_path = OUTPUT_DIR / "assets" / audio_filename
                                    audio_output_path.parent.mkdir(parents=True, exist_ok=True)
                                    
                                    saved_path = google_tts_service.save_audio(
                                        audio_result["audio_data"],
                                        audio_output_path
                                    )
                                    
                                    if saved_path and saved_path.exists():
                                        module["audioPath"] = str(saved_path)
                                        module["transcript"] = audio_result.get("text", "")
                                        success_count += 1
                                
                                # Small delay to avoid rate limiting
                                time.sleep(0.5)
                            except Exception as e:
                                logger.error(f"Failed to regenerate audio for module {module_num}: {e}", exc_info=True)
                                st.warning(f"Failed to regenerate audio for Module {module_num}: {e}")
                        
                        # Update session state
                        st.session_state.course_data = course_data
                        
                        progress_bar.progress(1.0)
                        status_text.text(f"✅ Successfully regenerated audio for {success_count}/{total_modules} modules!")
                        st.success(f"✅ Audio regeneration complete! {success_count} module(s) updated.")
                        time.sleep(1)
                        st.rerun()  # Reload to show new audio
                        
                except Exception as e:
                    st.error(f"Error regenerating all audio: {e}")
                    logger.error(f"Audio regeneration error: {e}", exc_info=True)
        
        if preview_button_viewer:
            try:
                with st.spinner(f"Generating preview with {viewer_accent} {viewer_gender} voice..."):
                    from services.google_tts_service import GoogleTTSService
                    google_tts_service = GoogleTTSService()
                    
                    preview_options = {
                        "accent": viewer_accent.lower(),
                        "gender": viewer_gender.lower(),
                        "speed": viewer_speed
                    }
                    
                    preview_result = google_tts_service.generate_audio(preview_text_viewer, preview_options)
                    
                    if preview_result.get("audio_data"):
                        st.audio(preview_result["audio_data"], format="audio/mpeg")
                        st.success(f"✅ Preview generated! ({viewer_accent} accent, {viewer_gender} gender, {viewer_speed}x speed)")
            except Exception as e:
                st.error(f"Error generating preview: {e}")
                logger.error(f"Voice preview error: {e}", exc_info=True)
    
    # Course header
    st.markdown(f"## {course_data['course']['title']}")
    st.markdown(f"**Description:** {course_data['course'].get('description', 'No description')}")
    
    # Course outline
    st.subheader("📑 Course Outline")
    outline_text = ""
    for module in course_data.get('modules', []):
        outline_text += f"{module['moduleNumber']}. {module['moduleTitle']}\n"
    st.markdown(outline_text if outline_text else "No modules available.")
    
    # Display Course Overview
    course_overview = course_data.get('course', {}).get('overview', '')
    course_learning_objectives = course_data.get('course', {}).get('learningObjectives', [])
    if course_overview:
        st.divider()
        st.subheader("📚 Course Overview")
        st.markdown(course_overview)
        
        # Display Course Learning Objectives
        if course_learning_objectives:
            st.markdown("**Course Learning Objectives:**")
            for obj in course_learning_objectives:
                st.markdown(f"- {obj}")
    
    # Display each module with inline editing and regenerate options
    for idx, module in enumerate(course_data.get('modules', [])):
        module_num = module.get('moduleNumber', idx + 1)
        
        st.divider()
        
        # Initialize edit mode state for this module
        edit_key = f"edit_mode_module_{module_num}"
        if edit_key not in st.session_state:
            st.session_state[edit_key] = False
        
        # Module header with edit/regenerate buttons
        col_header, col_edit, col_regen = st.columns([3, 1, 1])
        
        with col_header:
            if st.session_state[edit_key]:
                # Edit mode: show text input for title
                edited_title = st.text_input(
                    f"Module {module_num} Title",
                    value=module.get('moduleTitle', ''),
                    key=f"module_title_edit_{module_num}",
                    label_visibility="collapsed"
                )
                module['moduleTitle'] = edited_title
            else:
                st.subheader(f"Module {module_num}: {module['moduleTitle']}")
        
        with col_edit:
            edit_button_text = "✏️ Edit" if not st.session_state[edit_key] else "💾 Save"
            edit_button_type = "secondary" if not st.session_state[edit_key] else "primary"
            if st.button(edit_button_text, key=f"edit_toggle_{module_num}", use_container_width=True, type=edit_button_type):
                if st.session_state[edit_key]:
                    # Save mode: save all edits
                    # Title is already updated above
                    # Content edits are saved in their respective text areas
                    st.session_state.course_data = course_data
                    st.success(f"✅ Module {module_num} saved successfully!")
                    st.session_state[edit_key] = False
                    st.rerun()
                else:
                    # Enter edit mode
                    st.session_state[edit_key] = True
                    st.rerun()
        
        with col_regen:
            if st.button("🔄 Regenerate", key=f"regenerate_module_{module_num}", use_container_width=True, type="secondary"):
                # Regenerate module content
                try:
                    with st.spinner(f"Regenerating Module {module_num} content... This may take a few minutes."):
                        from services.gemini_service import GeminiService
                        from services.course_generator import CourseGenerator
                        import asyncio
                        
                        gemini_service = GeminiService()
                        
                        # Get original user input from metadata
                        original_user_input = course_data.get('metadata', {}).get('user_input', {})
                        if not original_user_input:
                            # Fallback: create basic user input from course data
                            original_user_input = {
                                "courseTitle": course_data.get('course', {}).get('title', 'Course'),
                                "targetAudience": "General",
                                "institute": "Not specified",
                                "relevantLaws": "US Federal Guidelines",
                                "tone": "Professional"
                            }
                        
                        # Regenerate module content
                        course_context = course_data.get('course', {})
                        module_content = asyncio.run(asyncio.to_thread(
                            gemini_service.generate_module_content,
                            module_num,
                            module.get('moduleTitle', f'Module {module_num}'),
                            course_context,
                            original_user_input
                        ))
                        
                        # Update module content
                        module['content'] = module_content
                        
                        # Regenerate knowledge check
                        knowledge_check = asyncio.run(asyncio.to_thread(
                            gemini_service.generate_knowledge_check,
                            module_content,
                            module.get('moduleTitle', f'Module {module_num}')
                        ))
                        module['knowledgeCheck'] = knowledge_check
                        
                        # Regenerate flashcards
                        from services.flashcard_generator import FlashcardGenerator
                        flashcard_gen = FlashcardGenerator()
                        flashcards = flashcard_gen.generate_flashcards(module_content)
                        module['flashcards'] = flashcards
                        
                        # Regenerate audio with current viewer settings
                        from services.google_tts_service import GoogleTTSService
                        from config import OUTPUT_DIR
                        
                        google_tts_service = GoogleTTSService()
                        audio_options = {
                            "accent": st.session_state.viewer_audio_accent.lower(),
                            "gender": st.session_state.viewer_audio_gender.lower(),
                            "speed": st.session_state.viewer_audio_speed
                        }
                        
                        audio_result = google_tts_service.generate_module_audio(
                            module_content,
                            audio_options
                        )
                        
                        # Save audio file
                        audio_filename = f"module_{module_num}_audio.mp3"
                        audio_output_path = OUTPUT_DIR / "assets" / audio_filename
                        audio_output_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        saved_path = google_tts_service.save_audio(
                            audio_result["audio_data"],
                            audio_output_path
                        )
                        
                        if saved_path and saved_path.exists():
                            module["audioPath"] = str(saved_path)
                            module["transcript"] = audio_result.get("text", "")
                        
                        # Update session state
                        st.session_state.course_data = course_data
                        
                        st.success(f"✅ Module {module_num} regenerated successfully!")
                        st.rerun()
                        
                except Exception as e:
                    st.error(f"Error regenerating Module {module_num}: {e}")
                    logger.error(f"Module regeneration error: {e}", exc_info=True)
        
        # Learning Objectives removed - only shown in course overview
        
        st.markdown(f"**Estimated Time:** {module.get('estimatedTime', 'N/A')}")
        
        # Module Content (formatted properly with inline editing)
        if 'content' in module and module['content']:
            st.markdown("### Content")
            
            if st.session_state[edit_key]:
                # Edit mode: show editable content
                content_data = module['content']
                
                # Edit sections
                if 'sections' in content_data and content_data['sections']:
                    for section_idx, section in enumerate(content_data['sections']):
                        with st.expander(f"Section {section_idx + 1}: {section.get('sectionTitle', 'Untitled')}", expanded=True):
                            # Section title
                            section_title = st.text_input(
                                "Section Title",
                                value=section.get('sectionTitle', ''),
                                key=f"section_title_{module_num}_{section_idx}"
                            )
                            section['sectionTitle'] = section_title
                            
                            # Section content
                            section_content = st.text_area(
                                "Section Content",
                                value=section.get('content', ''),
                                key=f"section_content_{module_num}_{section_idx}",
                                height=100
                            )
                            section['content'] = section_content
                            
                            # Concepts
                            if 'concepts' in section and section['concepts']:
                                st.markdown("**Concepts:**")
                                for concept_idx, concept in enumerate(section['concepts']):
                                    with st.expander(f"Concept {concept_idx + 1}: {concept.get('conceptTitle', 'Untitled')}", expanded=False):
                                        concept_title = st.text_input(
                                            "Concept Title",
                                            value=concept.get('conceptTitle', ''),
                                            key=f"concept_title_{module_num}_{section_idx}_{concept_idx}"
                                        )
                                        concept['conceptTitle'] = concept_title
                                        
                                        concept_explanation = st.text_area(
                                            "Explanation",
                                            value=concept.get('explanation', ''),
                                            key=f"concept_explanation_{module_num}_{section_idx}_{concept_idx}",
                                            height=80
                                        )
                                        concept['explanation'] = concept_explanation
                                        
                                        # Scenario
                                        if 'scenario' in concept:
                                            st.markdown("**Scenario:**")
                                            scenario_desc = st.text_area(
                                                "Description",
                                                value=concept['scenario'].get('description', ''),
                                                key=f"scenario_desc_{module_num}_{section_idx}_{concept_idx}",
                                                height=60
                                            )
                                            concept['scenario']['description'] = scenario_desc
                                            
                                            scenario_what = st.text_input(
                                                "What you should do",
                                                value=concept['scenario'].get('whatToDo', ''),
                                                key=f"scenario_what_{module_num}_{section_idx}_{concept_idx}"
                                            )
                                            concept['scenario']['whatToDo'] = scenario_what
                                            
                                            scenario_why = st.text_input(
                                                "Why it matters",
                                                value=concept['scenario'].get('whyItMatters', ''),
                                                key=f"scenario_why_{module_num}_{section_idx}_{concept_idx}"
                                            )
                                            concept['scenario']['whyItMatters'] = scenario_why
                
                # Module summary
                if 'summary' in content_data:
                    summary = st.text_area(
                        "Module Summary",
                        value=content_data.get('summary', ''),
                        key=f"module_summary_{module_num}",
                        height=80
                    )
                    content_data['summary'] = summary
            else:
                # View mode: show formatted content
                formatted_content = format_module_content_for_display(module['content'])
                st.markdown(formatted_content)
        
        # Display Image
        if module.get('imagePath'):
            image_path = Path(module['imagePath'])
            # Try absolute path first
            if not image_path.exists() and not image_path.is_absolute():
                # Try relative to output directory
                from config import OUTPUT_DIR
                alt_path = OUTPUT_DIR / "assets" / image_path.name
                if alt_path.exists():
                    image_path = alt_path
                    logger.info(f"Found image at alternative path: {alt_path}")
            
            if image_path.exists():
                try:
                    st.markdown("### Module Image")
                    st.image(str(image_path), caption=module.get('moduleTitle', 'Module Image'))
                    logger.info(f"Successfully displayed image: {image_path}")
                except Exception as e:
                    st.warning(f"Could not display image: {e}")
                    logger.error(f"Image display error for {image_path}: {e}", exc_info=True)
            else:
                st.warning(f"⚠️ Image file not found at: {image_path}")
                logger.warning(f"Image file not found for Module {module.get('moduleNumber', 'unknown')}: {image_path}")
                # Check if image exists in assets folder
                from config import OUTPUT_DIR
                assets_path = OUTPUT_DIR / "assets" / image_path.name
                if assets_path.exists():
                    st.info(f"Found image in assets folder. Path: {assets_path}")
                    try:
                        st.image(str(assets_path), caption=module.get('moduleTitle', 'Module Image'))
                        logger.info(f"Displayed image from assets folder: {assets_path}")
                    except Exception as e:
                        logger.error(f"Failed to display image from assets: {e}")
        else:
            st.info(f"No image generated for this module.")
        
        # Display Audio with Regeneration Option
        if module.get('audioPath'):
            audio_path = Path(module['audioPath'])
            if audio_path.exists():
                try:
                    st.markdown("### Module Audio")
                    
                    # Audio player and regeneration button in same row
                    col_audio, col_regen = st.columns([4, 1])
                    with col_audio:
                        with open(audio_path, 'rb') as audio_file:
                            audio_bytes = audio_file.read()
                            st.audio(audio_bytes, format='audio/mpeg')
                    
                    with col_regen:
                        module_num = module.get('moduleNumber', 0)
                        regenerate_key = f"regenerate_audio_{module_num}"
                        if st.button("🔄 Regenerate", key=regenerate_key, use_container_width=True, type="secondary"):
                            # Regenerate audio with current viewer settings
                            try:
                                with st.spinner(f"Regenerating audio for Module {module_num}..."):
                                    from services.google_tts_service import GoogleTTSService
                                    from config import OUTPUT_DIR
                                    
                                    google_tts_service = GoogleTTSService()
                                    
                                    # Get current viewer settings
                                    audio_options = {
                                        "accent": st.session_state.viewer_audio_accent.lower(),
                                        "gender": st.session_state.viewer_audio_gender.lower(),
                                        "speed": st.session_state.viewer_audio_speed
                                    }
                                    
                                    # Generate new audio
                                    audio_result = google_tts_service.generate_module_audio(
                                        module.get("content", {}),
                                        audio_options
                                    )
                                    
                                    # Save audio file
                                    audio_filename = f"module_{module_num}_audio.mp3"
                                    audio_output_path = OUTPUT_DIR / "assets" / audio_filename
                                    audio_output_path.parent.mkdir(parents=True, exist_ok=True)
                                    
                                    saved_path = google_tts_service.save_audio(
                                        audio_result["audio_data"],
                                        audio_output_path
                                    )
                                    
                                    if saved_path and saved_path.exists():
                                        # Update course data
                                        module["audioPath"] = str(saved_path)
                                        module["transcript"] = audio_result.get("text", "")
                                        
                                        # Update session state
                                        st.session_state.course_data = course_data
                                        
                                        st.success(f"✅ Audio regenerated successfully for Module {module_num}!")
                                        st.rerun()  # Reload the page to show new audio
                                    else:
                                        st.error("Failed to save regenerated audio file.")
                            except Exception as e:
                                st.error(f"Error regenerating audio: {e}")
                                logger.error(f"Audio regeneration error for module {module_num}: {e}", exc_info=True)
                    
                except Exception as e:
                    st.warning(f"Could not display audio: {e}")
                    logger.error(f"Audio display error: {e}")
            else:
                st.info(f"Audio file not found at: {audio_path}")
                
                # Offer to generate audio if file doesn't exist
                module_num = module.get('moduleNumber', 0)
                if st.button(f"🎵 Generate Audio for Module {module_num}", key=f"generate_audio_{module_num}"):
                    try:
                        with st.spinner(f"Generating audio for Module {module_num}..."):
                            from services.google_tts_service import GoogleTTSService
                            from config import OUTPUT_DIR
                            
                            google_tts_service = GoogleTTSService()
                            
                            audio_options = {
                                "accent": st.session_state.viewer_audio_accent.lower(),
                                "gender": st.session_state.viewer_audio_gender.lower(),
                                "speed": st.session_state.viewer_audio_speed
                            }
                            
                            audio_result = google_tts_service.generate_module_audio(
                                module.get("content", {}),
                                audio_options
                            )
                            
                            audio_filename = f"module_{module_num}_audio.mp3"
                            audio_output_path = OUTPUT_DIR / "assets" / audio_filename
                            audio_output_path.parent.mkdir(parents=True, exist_ok=True)
                            
                            saved_path = google_tts_service.save_audio(
                                audio_result["audio_data"],
                                audio_output_path
                            )
                            
                            if saved_path:
                                module["audioPath"] = str(saved_path)
                                module["transcript"] = audio_result.get("text", "")
                                st.session_state.course_data = course_data
                                st.success(f"✅ Audio generated successfully!")
                                st.rerun()
                    except Exception as e:
                        st.error(f"Error generating audio: {e}")
                        logger.error(f"Audio generation error: {e}", exc_info=True)
        
        # Knowledge Check with inline editing
        if module.get('knowledgeCheck'):
            st.markdown("### Knowledge Check")
            kc = module['knowledgeCheck']
            
            if st.session_state[edit_key]:
                # Edit mode
                kc_question = st.text_area(
                    "Question",
                    value=kc.get('question', ''),
                    key=f"kc_question_{module_num}",
                    height=80
                )
                kc['question'] = kc_question
                
                if kc.get('options'):
                    st.markdown("**Options:**")
                    for key, value in kc['options'].items():
                        option_value = st.text_input(
                            f"Option {key}",
                            value=value,
                            key=f"kc_option_{module_num}_{key}"
                        )
                        kc['options'][key] = option_value
                
                kc_correct = st.text_input(
                    "Correct Answer",
                    value=kc.get('correctAnswer', ''),
                    key=f"kc_correct_{module_num}"
                )
                kc['correctAnswer'] = kc_correct
                
                if kc.get('feedback'):
                    kc_feedback_correct = st.text_area(
                        "Correct Feedback",
                        value=kc['feedback'].get('correct', ''),
                        key=f"kc_feedback_correct_{module_num}",
                        height=60
                    )
                    kc['feedback']['correct'] = kc_feedback_correct
                    
                    kc_feedback_incorrect = st.text_area(
                        "Incorrect Feedback",
                        value=kc['feedback'].get('incorrect', ''),
                        key=f"kc_feedback_incorrect_{module_num}",
                        height=60
                    )
                    kc['feedback']['incorrect'] = kc_feedback_incorrect
            else:
                # View mode
                st.markdown(f"**Question:** {kc.get('question', 'N/A')}")
                
                if kc.get('options'):
                    st.markdown("**Options:**")
                    for key, value in kc['options'].items():
                        st.markdown(f"- {key}. {value}")
                
                st.markdown(f"**Correct Answer:** {kc.get('correctAnswer', 'N/A')}")
                
                if kc.get('feedback'):
                    if kc['feedback'].get('correct'):
                        st.success(f"✅ Correct feedback: {kc['feedback']['correct']}")
                    if kc['feedback'].get('incorrect'):
                        st.info(f"❌ Incorrect feedback: {kc['feedback']['incorrect']}")
        
        # Flashcards with inline editing
        if module.get('flashcards'):
            st.markdown("### Flashcards")
            for flashcard_idx, flashcard in enumerate(module['flashcards']):
                if st.session_state[edit_key]:
                    # Edit mode
                    with st.expander(f"Flashcard {flashcard_idx + 1}", expanded=False):
                        flashcard_front = st.text_area(
                            "Front",
                            value=flashcard.get('front', ''),
                            key=f"flashcard_front_{module_num}_{flashcard_idx}",
                            height=60
                        )
                        flashcard['front'] = flashcard_front
                        
                        flashcard_back = st.text_area(
                            "Back",
                            value=flashcard.get('back', ''),
                            key=f"flashcard_back_{module_num}_{flashcard_idx}",
                            height=60
                        )
                        flashcard['back'] = flashcard_back
                else:
                    # View mode
                    with st.expander(f"Flashcard {flashcard_idx + 1}"):
                        st.markdown(f"**Front:** {flashcard.get('front', 'N/A')}")
                        st.markdown(f"**Back:** {flashcard.get('back', 'N/A')}")
    
    # Final Quiz
    st.divider()
    st.subheader("📝 Final Quiz")
    if 'quiz' in course_data and course_data['quiz']:
        quiz = course_data['quiz']
        st.markdown(f"**Total Questions:** {len(quiz.get('questions', []))}")
        
        for idx, question in enumerate(quiz.get('questions', []), 1):
            with st.expander(f"Question {idx}"):
                st.markdown(f"**{question.get('question', 'N/A')}**")
                
                if question.get('options'):
                    st.markdown("**Options:**")
                    for key, value in question['options'].items():
                        st.markdown(f"- {key}. {value}")
                
                st.markdown(f"**Correct Answer:** {question.get('correctAnswer', 'N/A')}")
                
                if question.get('feedback'):
                    if question['feedback'].get('correct'):
                        st.success(f"✅ Correct: {question['feedback']['correct']}")
                    if question['feedback'].get('incorrect'):
                        st.info(f"❌ Incorrect: {question['feedback']['incorrect']}")
    else:
        st.info("No quiz available.")

def show_settings_page():
    """Settings page"""
    st.header("⚙️ Settings")
    
    st.subheader("API Configuration")
    
    from config import GEMINI_API_KEY, GAMMA_API_KEY
    
    st.success("""
    **✅ For End Users:** No API keys needed! Simply enter your course details and get your generated course.
    The app is fully configured and ready to use.
    """)
    
    # Show API key status for admins (in expander, masked)
    with st.expander("🔧 Server Configuration Status (Admin Only)", expanded=False):
        def mask_key(key):
            if not key:
                return "❌ Not configured"
            return f"✅ Configured (ends with ...{key[-4:]})"
        
        st.write("**API Key Status:**")
        st.write(f"- Gemini API: {mask_key(GEMINI_API_KEY)} (used for content generation and TTS)")
        st.write(f"- Gamma API: {mask_key(GAMMA_API_KEY)}")
        st.caption("API keys are configured as environment variables on the server/deployment platform.")
        st.info("See `DEPLOYMENT.md` for setup instructions for developers/admins.")
    
    st.subheader("Gemini Model Selection")
    from config import GEMINI_MODEL
    current_model = st.selectbox(
        "Select Gemini Model",
        ["gemini-3-pro-preview", "gemini-3-flash-preview"],
        index=0 if GEMINI_MODEL == "gemini-3-pro-preview" else 1,
        help="gemini-3-pro-preview: Highest quality, best for complex content. gemini-3-flash-preview: Fast and reliable, good for quick generation."
    )
    
    if current_model != GEMINI_MODEL:
        st.warning(f"⚠️ Model change requires app restart. Set GEMINI_MODEL={current_model} in your .env file or restart the app.")
        st.code(f"GEMINI_MODEL={current_model}")
    
    st.info(f"**Current Model:** {GEMINI_MODEL}")
    
    st.subheader("Generation Settings")
    st.write(f"**Max Modules:** 2")
    st.write(f"**Quiz Questions:** 10")
    st.write(f"**Audio WPM Range:** 140-160")
    st.write(f"**Generation Timeout:** 10 minutes")
    
    # Voice Management Section
    st.divider()
    st.subheader("🔊 Voice & Accent Management")
    
    st.info("""
    **Google Gemini TTS:**
    
    The app now uses **Google Gemini TTS** (via the same Gemini API key) for text-to-speech.
    This provides:
    - ✅ Same API key as content generation (no separate key needed)
    - ✅ 30+ voice options with different characteristics
    - ✅ Support for multiple accents (American, British, Indian) via language codes
    - ✅ Cost-effective pay-as-you-go pricing
    
    **Voice Configuration:**
    - **Voice Names**: Predefined names like "Zephyr" (bright female), "Puck" (upbeat male), "Charon" (informative male)
    - **Accents**: Controlled via language codes:
      - `en-US` for American accent
      - `en-GB` for British accent  
      - `en-IN` for Indian accent
    - **Gender**: Selected via voice name (each voice has a gender characteristic)
    - Voices are configured in `services/google_tts_service.py` in the `voice_configs` dictionary
    
    **Note**: Unlike ElevenLabs (which used voice IDs), Google TTS uses voice names combined with language codes to achieve different accents and genders.
    """)
    
    if st.button("📋 List Available Google TTS Voices", use_container_width=True, type="secondary"):
        try:
            with st.spinner("Fetching available voices from Google TTS..."):
                from services.google_tts_service import GoogleTTSService
                google_tts_service = GoogleTTSService()
                voices = google_tts_service.list_available_voices()
                
                if voices:
                    st.success(f"✅ Found {len(voices)} available voices!")
                    st.markdown("### Available Voices:")
                    
                    # Display voices in a table format
                    voice_data = []
                    for voice in voices:
                        voice_data.append({
                            "Name": voice.get('name', 'Unknown'),
                            "Description": voice.get('description', 'N/A'),
                            "Gender": voice.get('gender', 'N/A'),
                            "Accent": voice.get('accent', 'N/A')
                        })
                    
                    if voice_data:
                        import pandas as pd
                        df = pd.DataFrame(voice_data)
                        st.dataframe(df, use_container_width=True, hide_index=True)
                        
                        st.markdown("**💡 Tip:** Voice names can be customized in `services/google_tts_service.py` to match your preferences.")
                        st.info("**Note:** Google TTS uses language codes (en-US, en-GB, en-IN) to control accents, combined with voice names for gender/style.")
                    else:
                        st.warning("No voice details available.")
                else:
                    st.warning("Could not retrieve voices from Google TTS API.")
                    st.info("**Alternative:** Visit [Google Gemini TTS Documentation](https://ai.google.dev/gemini-api/docs/speech-generation) for more information.")
                    
        except Exception as e:
            st.error(f"Error listing voices: {e}")
            logger.error(f"Error listing voices: {e}", exc_info=True)
            st.info("""
            **Troubleshooting:**
            - Check that your GEMINI_API_KEY is configured correctly
            - Ensure the Gemini API is enabled in your Google Cloud project
            - Check the application logs for more details
            """)

def sanitize_filename(filename: str) -> str:
    """Sanitize a string to be used as a filename"""
    import re
    # Remove or replace invalid characters for filenames
    # Replace spaces and special chars with hyphens, keep alphanumeric
    sanitized = re.sub(r'[<>:"/\\|?*]', '', filename)  # Remove invalid chars
    sanitized = re.sub(r'\s+', '-', sanitized)  # Replace spaces with hyphens
    sanitized = re.sub(r'-+', '-', sanitized)  # Replace multiple hyphens with single
    sanitized = sanitized.strip('-')  # Remove leading/trailing hyphens
    # Limit length to avoid filesystem issues
    if len(sanitized) > 100:
        sanitized = sanitized[:100].rstrip('-')
    return sanitized if sanitized else "course"


def download_xapi_package(course_data: Dict[str, Any]):
    """Generate and provide download for xAPI package"""
    try:
        with st.spinner("Generating xAPI package..."):
            # Get course title and sanitize for filename
            course_title = course_data['course'].get('title', 'Course')
            course_filename = sanitize_filename(course_title)
            
            # Still use course_id for internal directory structure
            course_id = course_data['course'].get('id', f"course-{int(time.time())}")
            # Create unique key suffix to ensure no conflicts
            unique_suffix = f"{course_id}_{int(time.time() * 1000)}"
            output_path = OUTPUT_DIR / course_id
            output_path.mkdir(parents=True, exist_ok=True)
            
            # Generate xAPI package
            package_path = xAPIGenerator_instance.generate_package(course_data, str(output_path))
            
            # Create ZIP file with course title as filename
            zip_path = OUTPUT_DIR / f"{course_filename}.zip"
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_path in Path(package_path).rglob('*'):
                    if file_path.is_file():
                        arcname = file_path.relative_to(package_path)
                        zipf.write(file_path, arcname)
            
            # Provide downloads
            col1, col2 = st.columns(2)
            
            with col1:
                with open(zip_path, 'rb') as f:
                    st.download_button(
                        label="📦 Download xAPI Package (ZIP)",
                        data=f.read(),
                        file_name=f"{course_filename}.zip",
                        mime="application/zip",
                        use_container_width=True,
                        key=f"download_xapi_zip_{unique_suffix}"
                    )
            
            with col2:
                # Provide separate JSON download
                json_path = output_path / "course.json"
                if json_path.exists():
                    with open(json_path, 'r', encoding='utf-8') as f:
                        json_data = f.read()
                        st.download_button(
                            label="📄 Download Course JSON",
                            data=json_data,
                            file_name=f"{course_filename}.json",
                            mime="application/json",
                            use_container_width=True,
                            key=f"download_course_json_{unique_suffix}"
                        )
            
            st.success(f"✅ xAPI package ready! Contains all course content, images, audio, flashcards, and LMS-ready files.")
            
            # Add PDF download option
            st.subheader("📄 Download PDF (Audio Excluded)")
            try:
                from generators.pdf_generator import pdf_generator_instance
                
                pdf_path = OUTPUT_DIR / f"{course_filename}.pdf"
                pdf_generator_instance.generate_pdf(course_data, pdf_path)
                
                with open(pdf_path, 'rb') as f:
                    st.download_button(
                        label="📄 Download Course PDF (Audio Excluded)",
                        data=f.read(),
                        file_name=f"{course_filename}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key=f"download_course_pdf_{unique_suffix}"
                    )
                st.success("✅ PDF generated successfully! Audio is excluded from the PDF.")
            except Exception as e:
                st.warning(f"⚠️ Could not generate PDF: {e}")
                logger.warning(f"PDF generation error: {e}", exc_info=True)
            
    except Exception as e:
        st.error(f"Error generating xAPI package: {e}")
        logger.error(f"xAPI generation error: {e}", exc_info=True)


def show_upload_images_page():
    """Page for uploading images to match with course modules"""
    st.header("🖼️ Upload Image Files")
    
    # Load existing course
    course_loader = CourseLoader()
    existing_course_data = None
    
    # Try to load from session state first
    if st.session_state.course_data:
        existing_course_data = st.session_state.course_data
        # Extract course title from various possible structures
        course_title = 'Unknown'
        if existing_course_data.get('course'):
            course_title = existing_course_data['course'].get('title', 'Unknown')
        elif existing_course_data.get('courseTitle'):
            course_title = existing_course_data['courseTitle']
        elif existing_course_data.get('title'):
            course_title = existing_course_data['title']
        st.info(f"ℹ️ Using course from session: {course_title}")
    else:
        # Allow file upload for course
        st.subheader("Step 1: Load Course")
        course_file = st.file_uploader(
            "Upload course file (JSON, DOC, DOCX, PDF, PPTX, or xAPI ZIP)",
            type=['json', 'doc', 'docx', 'pdf', 'pptx', 'zip'],
            help="Upload the course file to which you want to add images. Supports:\n- JSON: Generated course file\n- xAPI ZIP: Previously exported xAPI package with modules\n- DOC/DOCX/PDF/PPTX: Document files (will offer course generation)"
        )
        
        if course_file:
            try:
                with st.spinner("Loading course file..."):
                    temp_path = UPLOADS_DIR / course_file.name
                    temp_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    with open(temp_path, "wb") as f:
                        f.write(course_file.getbuffer())
                    
                    existing_course_data = course_loader.load_course(temp_path)
                    
                    if existing_course_data:
                        # Extract course title from various possible structures
                        course_title = 'Unknown'
                        if existing_course_data.get('course'):
                            course_title = existing_course_data['course'].get('title', 'Unknown')
                        elif existing_course_data.get('courseTitle'):
                            course_title = existing_course_data['courseTitle']
                        elif existing_course_data.get('title'):
                            course_title = existing_course_data['title']
                        st.success(f"✅ Loaded course: {course_title}")
                        st.session_state.course_data = existing_course_data
                    else:
                        st.error("❌ Could not load course data from file.")
                        return
            except Exception as e:
                st.error(f"Error loading course: {e}")
                logger.error(f"Course loading error: {e}", exc_info=True)
                return
    
    if not existing_course_data:
        st.warning("⚠️ Please load a course first.")
        return
    
    # Check if this is extracted document content (no modules yet) - offer to regenerate
    if existing_course_data.get('extracted_content') and not existing_course_data.get('modules'):
        st.warning("⚠️ This appears to be a document file (PDF/DOCX/PPTX) that hasn't been converted to a course yet.")
        
        st.info("💡 **To upload images, we need to first generate a course structure from this document.**")
        
        # Offer to regenerate the course from document content
        with st.expander("🔄 Generate Course Structure from Document", expanded=True):
            st.write("We can automatically generate a course structure with modules from the document content.")
            st.write("**Note:** This will require some course generation parameters. You can specify basic settings or use defaults.")
            
            col1, col2 = st.columns(2)
            with col1:
                target_audience = st.text_input(
                    "Target Audience (optional)",
                    value="",
                    help="Who is this course for? (e.g., 'Food handlers', 'Healthcare workers')"
                )
            
            with col2:
                institute = st.text_input(
                    "Institute/Organization (optional)",
                    value="",
                    help="Name of your organization"
                )
            
            if st.button("🚀 Generate Course Structure from Document", type="primary", use_container_width=True):
                try:
                    # Prepare regeneration input
                    course_title = existing_course_data.get('course', {}).get('title', 'Course')
                    
                    regeneration_input = {
                        "courseTitle": course_title,
                        "targetAudience": target_audience or "General audience",
                        "institute": institute or "",
                        "tone": "Professional",
                        "generationType": "regenerate",
                        "existingCourseData": existing_course_data,
                        "audioOptions": {
                            "accent": "US",
                            "gender": "Neutral",
                            "speed": "Normal"
                        }
                    }
                    
                    with st.spinner("🔄 Generating course structure from document... This may take a few minutes."):
                        course_generator = CourseGenerator()
                        progress_placeholder = st.empty()
                        
                        def progress_callback(progress, message):
                            progress_placeholder.progress(progress / 100, text=message)
                        
                        # Generate course asynchronously
                        import asyncio
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        new_course_data = loop.run_until_complete(
                            course_generator.generate_course(regeneration_input, progress_callback)
                        )
                        loop.close()
                        
                        if new_course_data:
                            st.session_state.course_data = new_course_data
                            existing_course_data = new_course_data
                            st.success("✅ Course structure generated successfully! You can now upload images.")
                            st.rerun()
                        else:
                            st.error("❌ Failed to generate course structure. Please try again.")
                except Exception as e:
                    st.error(f"❌ Error generating course structure: {e}")
                    logger.error(f"Course regeneration error: {e}", exc_info=True)
        
        st.info("💡 **Alternative:** Load a previously generated course file (JSON or xAPI ZIP) that already contains modules.")
        return
    
    # Display modules
    modules = existing_course_data.get('modules', [])
    if not modules:
        st.warning("⚠️ No modules found in course.")
        st.info("💡 The loaded course file doesn't contain module structure. Please load a generated course file (JSON or xAPI ZIP) that includes modules.")
        return
    
    st.subheader("Step 2: Upload Images")
    st.info("📋 Upload image files (JPEG, JPG, PNG, GIF, WEBP, BMP) or ZIP files containing images. Images will be matched to modules by filename or you can specify manually.")
    
    # Image and ZIP upload
    uploaded_files = st.file_uploader(
        "Upload image files or ZIP archive",
        type=['jpeg', 'jpg', 'png', 'gif', 'webp', 'bmp', 'zip'],
        accept_multiple_files=True,
        help="Upload one or more image files or ZIP files containing images. ZIP files will be extracted and image files will be extracted from them. Images will be matched to modules based on filename or manual selection."
    )
    
    # Store uploaded_image_paths in session state to persist across reruns
    if 'uploaded_image_paths' not in st.session_state:
        st.session_state.uploaded_image_paths = {}
    
    if uploaded_files:
        # Store image-to-module mappings
        image_mappings = {}
        
        # Only process files if we don't have them in session state yet
        # Check by comparing file count or using a hash of uploaded file names
        uploaded_files_hash = hash(tuple(sorted(f.name for f in uploaded_files)))
        files_processed_key = f"files_processed_{uploaded_files_hash}"
        
        if files_processed_key not in st.session_state:
            # Clear previous uploads and process new ones
            st.session_state.uploaded_image_paths = {}
            
            # Save uploaded files temporarily
            temp_image_dir = UPLOADS_DIR / "temp_images"
            temp_image_dir.mkdir(parents=True, exist_ok=True)
            
            # Process uploaded files (images and ZIPs)
            extracted_image_count = 0
            zip_file_count = 0
            
            for uploaded_file in uploaded_files:
                file_ext = Path(uploaded_file.name).suffix.lower()
                
                if file_ext == '.zip':
                    # Extract ZIP file
                    zip_file_count += 1
                    try:
                        with st.spinner(f"Extracting images from {uploaded_file.name}..."):
                            # Save ZIP file temporarily
                            temp_zip_path = temp_image_dir / uploaded_file.name
                            with open(temp_zip_path, "wb") as f:
                                f.write(uploaded_file.getbuffer())
                            
                            # Extract ZIP and filter for image files only
                            image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
                            extracted_images = []
                            
                            with zipfile.ZipFile(temp_zip_path, 'r') as zip_ref:
                                # Get list of files in ZIP
                                zip_file_list = zip_ref.namelist()
                                
                                # Filter and extract only image files
                                for zip_item in zip_file_list:
                                    # Skip directories
                                    if zip_item.endswith('/'):
                                        continue
                                    
                                    # Check if file is an image
                                    item_ext = Path(zip_item).suffix.lower()
                                    if item_ext in image_extensions:
                                        # Extract image file
                                        item_name = Path(zip_item).name
                                        # Handle duplicate names by adding prefix
                                        extract_path = temp_image_dir / item_name
                                        counter = 1
                                        while extract_path.exists():
                                            name_part = extract_path.stem
                                            extract_path = temp_image_dir / f"{name_part}_{counter}{extract_path.suffix}"
                                            counter += 1
                                        
                                        # Extract the file
                                        with zip_ref.open(zip_item) as source, open(extract_path, "wb") as target:
                                            target.write(source.read())
                                        
                                        st.session_state.uploaded_image_paths[extract_path.name] = extract_path
                                        extracted_images.append(extract_path.name)
                                        extracted_image_count += 1
                            
                            # Clean up ZIP file
                            temp_zip_path.unlink(missing_ok=True)
                            
                            if extracted_images:
                                logger.info(f"Extracted {len(extracted_images)} image(s) from {uploaded_file.name}")
                            else:
                                st.warning(f"⚠️ No image files found in {uploaded_file.name}")
                                
                    except zipfile.BadZipFile:
                        st.error(f"❌ Invalid ZIP file: {uploaded_file.name}")
                        logger.error(f"Invalid ZIP file: {uploaded_file.name}")
                    except Exception as e:
                        st.error(f"❌ Error extracting ZIP file {uploaded_file.name}: {e}")
                        logger.error(f"ZIP extraction error: {e}", exc_info=True)
                
                elif file_ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']:
                    # Regular image file
                    temp_img_path = temp_image_dir / uploaded_file.name
                    # Handle duplicate names
                    counter = 1
                    original_path = temp_img_path
                    while temp_img_path.exists():
                        name_part = original_path.stem
                        temp_img_path = temp_image_dir / f"{name_part}_{counter}{original_path.suffix}"
                        counter += 1
                    
                    with open(temp_img_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    st.session_state.uploaded_image_paths[temp_img_path.name] = temp_img_path
            
            # Mark files as processed after loop completes
            st.session_state[files_processed_key] = True
        else:
            # Files already processed, use session state
            extracted_image_count = sum(1 for v in st.session_state.uploaded_image_paths.values() if isinstance(v, Path))
            zip_file_count = 0  # Don't know how many ZIPs were processed
        
        uploaded_image_paths = st.session_state.uploaded_image_paths
        
        # Show summary
        total_images = len(uploaded_image_paths)
        if zip_file_count > 0:
            st.success(f"✅ Processed {len(uploaded_files)} file(s): {zip_file_count} ZIP file(s) extracted {extracted_image_count} image(s), {total_images - extracted_image_count} direct image(s) uploaded. Total: {total_images} image(s) available.")
        else:
            st.success(f"✅ {total_images} image file(s) uploaded")
        
        # Intelligent image-to-module matching
        def extract_keywords(text):
            """Extract meaningful keywords from text - iterates through ALL relevant keywords"""
            # Remove special characters, convert to lowercase
            text = re.sub(r'[^\w\s]', ' ', text.lower())
            # Split into words
            words = text.split()
            # Filter out common stop words and short words
            stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'should', 'could', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'from', 'into', 'through', 'during', 'including', 'until', 'against', 'among', 'throughout', 'despite', 'towards', 'upon', 'about', 'over', 'under', 'above', 'below', 'up', 'down', 'out', 'off', 'away', 'back', 'more', 'most', 'other', 'some', 'such', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'can', 'will', 'just', 'don', 'should', 'now'}
            keywords = [w for w in words if len(w) > 2 and w not in stop_words]
            
            # Also extract multi-word phrases (2-3 words) for better matching
            phrases = []
            for i in range(len(words) - 1):
                if len(words[i]) > 2 and len(words[i+1]) > 2:
                    phrase = f"{words[i]} {words[i+1]}"
                    if not any(sw in phrase for sw in stop_words):
                        phrases.append(phrase)
            
            # Return both individual keywords and phrases
            return set(keywords + phrases)
        
        def calculate_match_score(module_text, image_filename):
            """Calculate matching score between module content and image filename
            Iterates through ALL relevant keywords from both module name and image filename"""
            module_keywords = extract_keywords(module_text)
            image_keywords = extract_keywords(image_filename)
            
            # Direct keyword overlap (exact matches)
            overlap = len(module_keywords & image_keywords)
            
            # Check for module number in filename
            module_num_match = 0
            if any(char.isdigit() for char in str(module_text)):
                # Extract numbers from module text (e.g., "Module 1" -> "1")
                module_nums = re.findall(r'\b\d+\b', str(module_text))
                image_nums = re.findall(r'\b\d+\b', image_filename)
                if any(mn in image_nums for mn in module_nums):
                    module_num_match = 5
            
            # Substring matches - iterate through ALL module keywords
            substring_score = 0
            image_filename_lower = image_filename.lower()
            for keyword in module_keywords:
                # Check if keyword appears in image filename
                if len(keyword) > 3:
                    # Exact word match
                    if keyword in image_filename_lower:
                        substring_score += 3
                    # Partial match (word contains keyword or vice versa)
                    elif any(kw in image_filename_lower for kw in image_keywords if keyword in kw or kw in keyword):
                        substring_score += 1
            
            # Also check if image keywords appear in module text
            module_text_lower = module_text.lower()
            for img_keyword in image_keywords:
                if len(img_keyword) > 3 and img_keyword in module_text_lower:
                    substring_score += 2
            
            # Total score
            total_score = (overlap * 4) + module_num_match + substring_score
            return total_score
        
        def find_best_matches_for_module(module_text, uploaded_image_paths, excluded_images=None, limit=3):
            """Find top N best matching images for a module, excluding specified images"""
            if excluded_images is None:
                excluded_images = set()
            
            # Calculate scores for all available images
            image_scores = []
            for img_name in uploaded_image_paths.keys():
                if img_name in excluded_images:
                    continue
                
                score = calculate_match_score(module_text, img_name)
                image_scores.append({
                    'image_name': img_name,
                    'score': score,
                    'confidence': 'high' if score >= 5 else 'medium' if score >= 3 else 'low' if score >= 2 else 'none'
                })
            
            # Sort by score (descending) and return top N
            image_scores.sort(key=lambda x: x['score'], reverse=True)
            return image_scores[:limit]
        
        def auto_match_images_to_modules(modules, uploaded_image_paths):
            """Automatically match images to modules based on keywords"""
            matches = {}
            used_images = set()
            
            # Extract module content for better matching
            module_contents = {}
            for idx, module in enumerate(modules, 1):
                module_num = module.get('moduleNumber', idx)
                module_title = module.get('moduleTitle', f'Module {module_num}')
                
                # Build text from module title and section titles
                module_text = module_title
                # Also check for 'content' key at module level (older structure)
                if 'content' in module and isinstance(module['content'], dict):
                    if 'sections' in module['content']:
                        for section in module['content'].get('sections', []):
                            if 'sectionTitle' in section:
                                module_text += " " + section['sectionTitle']
                            if 'content' in section:
                                module_text += " " + str(section['content'])[:200]  # First 200 chars
                # Check for sections directly in module (newer structure)
                elif 'sections' in module:
                    for section in module.get('sections', []):
                        if 'sectionTitle' in section:
                            module_text += " " + section['sectionTitle']
                        if 'content' in section:
                            module_text += " " + str(section['content'])[:200]  # First 200 chars
                
                module_contents[module_num] = module_text
            
            # Match each module to best image
            for module_num, module_text in module_contents.items():
                best_match = None
                best_score = 0
                
                for img_name in uploaded_image_paths.keys():
                    if img_name in used_images:
                        continue
                    
                    score = calculate_match_score(module_text, img_name)
                    if score > best_score:
                        best_score = score
                        best_match = img_name
                
                # Only assign if score is above threshold
                if best_match and best_score >= 2:
                    matches[module_num] = {
                        'image_name': best_match,
                        'score': best_score,
                        'confidence': 'high' if best_score >= 5 else 'medium' if best_score >= 3 else 'low',
                        'alternatives': []  # Will be populated when needed
                    }
                    used_images.add(best_match)
                else:
                    matches[module_num] = {
                        'image_name': None,
                        'score': 0,
                        'confidence': 'none',
                        'alternatives': []
                    }
            
            return matches
        
        # Perform auto-matching if not already done
        matches_key = f"image_matches_{hash(str(sorted(uploaded_image_paths.keys())))}"
        if matches_key not in st.session_state:
            with st.spinner("🤖 Automatically matching images to modules..."):
                st.session_state[matches_key] = auto_match_images_to_modules(modules, uploaded_image_paths)
        
        auto_matches = st.session_state[matches_key]
        
        if total_images > 0:
            # Bulk action buttons
            col_approve_all, col_reject_all, col_spacer = st.columns([1, 1, 4])
            
            with col_approve_all:
                if st.button("✅ Approve All Matches", key="approve_all_images", type="primary", use_container_width=True):
                    # Approve all matched images, prioritizing recently approved images
                    for idx, module in enumerate(modules, 1):
                        module_num = module.get('moduleNumber', idx)
                        approved_key = f"module_{module_num}_approved"
                        rejected_key = f"module_{module_num}_rejected"
                        manual_select_key = f"module_{module_num}_manual_select"
                        
                        # Check if user has recently approved an image for this module
                        recently_approved = st.session_state.get('recently_approved_images', {}).get(module_num)
                        
                        if recently_approved:
                            # Use recently approved image
                            st.session_state[approved_key] = True
                            st.session_state[rejected_key] = False
                            st.session_state[manual_select_key] = recently_approved
                        else:
                            # Use auto-matched image
                            match_data = auto_matches.get(module_num, {})
                            matched_image = match_data.get('image_name')
                            
                            if matched_image:
                                st.session_state[approved_key] = True
                                st.session_state[rejected_key] = False
                                st.session_state[manual_select_key] = matched_image
                    
                    st.success("✅ All image matches have been approved!")
                    st.rerun()
            
            with col_reject_all:
                if st.button("❌ Reject All Matches", key="reject_all_images", use_container_width=True):
                    # Reject all matched images
                    for idx, module in enumerate(modules, 1):
                        module_num = module.get('moduleNumber', idx)
                        approved_key = f"module_{module_num}_approved"
                        rejected_key = f"module_{module_num}_rejected"
                        
                        st.session_state[approved_key] = False
                        st.session_state[rejected_key] = True
                    
                    st.warning("❌ All image matches have been rejected. Please select images manually for each module.")
                    st.rerun()
            
            st.markdown("---")  # Separator
        
        # Display matches for approval/rejection
        for idx, module in enumerate(modules, 1):
            module_num = module.get('moduleNumber', idx)
            module_title = module.get('moduleTitle', f'Module {module_num}')
            
            match_data = auto_matches.get(module_num, {})
            matched_image = match_data.get('image_name')
            match_score = match_data.get('score', 0)
            confidence = match_data.get('confidence', 'none')
            
            # Session state keys for approval/rejection
            approved_key = f"module_{module_num}_approved"
            rejected_key = f"module_{module_num}_rejected"
            manual_select_key = f"module_{module_num}_manual_select"
            
            with st.expander(f"Module {module_num}: {module_title}", expanded=True):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    if matched_image:
                        # Show matched image with confidence indicator
                        confidence_colors = {
                            'high': '🟢',
                            'medium': '🟡',
                            'low': '🟠',
                            'none': '⚪'
                        }
                        confidence_icons = {
                            'high': '✅',
                            'medium': '⚠️',
                            'low': '❓',
                            'none': '❌'
                        }
                        
                        st.markdown(f"**Matched Image:** `{matched_image}`")
                        st.markdown(f"{confidence_icons.get(confidence, '❓')} Confidence: **{confidence.upper()}** (Score: {match_score})")
                        
                        # Show image preview
                        st.image(
                            uploaded_image_paths[matched_image],
                            caption=matched_image,
                            width=400
                        )
                        
                        # Check if already approved/rejected
                        if st.session_state.get(approved_key, False):
                            # Get the approved image (could be original match or manually selected)
                            approved_image = st.session_state.get(manual_select_key, matched_image)
                            if approved_image == "None":
                                approved_image = matched_image
                            
                            st.success("✅ **Approved** - This match has been accepted.")
                            image_mappings[module_num] = {
                                "image_name": approved_image,
                                "image_path": uploaded_image_paths[approved_image]
                            }
                            
                            # Show the approved image
                            st.image(
                                uploaded_image_paths[approved_image],
                                caption=approved_image,
                                width=400
                            )
                        elif st.session_state.get(rejected_key, False):
                            st.warning("❌ **Rejected** - Showing alternative matches below.")
                            
                            # Get module text for finding alternatives
                            module_text = module_title
                            if 'content' in module and isinstance(module['content'], dict):
                                if 'sections' in module['content']:
                                    for section in module['content'].get('sections', []):
                                        if 'sectionTitle' in section:
                                            module_text += " " + section['sectionTitle']
                                        if 'content' in section:
                                            module_text += " " + str(section['content'])[:200]
                            elif 'sections' in module:
                                for section in module.get('sections', []):
                                    if 'sectionTitle' in section:
                                        module_text += " " + section['sectionTitle']
                                    if 'content' in section:
                                        module_text += " " + str(section['content'])[:200]
                            
                            # Find ALL available images (excluding rejected ones)
                            rejected_images = {matched_image}
                            # Also exclude images already used by other approved modules
                            for other_mod_num, other_match in auto_matches.items():
                                if other_mod_num != module_num:
                                    other_approved_key = f"module_{other_mod_num}_approved"
                                    if st.session_state.get(other_approved_key, False):
                                        other_image = st.session_state.get(f"module_{other_mod_num}_manual_select", other_match.get('image_name'))
                                        if other_image and other_image != "None":
                                            rejected_images.add(other_image)
                            
                            # Get ALL available images sorted by match score
                            all_alternatives = find_best_matches_for_module(module_text, uploaded_image_paths, rejected_images, limit=1000)  # Get all
                            
                            if all_alternatives:
                                st.info(f"📋 **All Available Images** ({len(all_alternatives)} options):")
                                
                                # Show images in a grid
                                num_cols = 3
                                for i in range(0, len(all_alternatives), num_cols):
                                    cols = st.columns(num_cols)
                                    for j, alt in enumerate(all_alternatives[i:i+num_cols]):
                                        with cols[j]:
                                            st.image(
                                                uploaded_image_paths[alt['image_name']],
                                                caption=f"{alt['image_name']}\n(Score: {alt['score']})",
                                                use_container_width=True
                                            )
                                            if st.button(f"✅ Select", key=f"select_alt_{module_num}_{alt['image_name']}", use_container_width=True):
                                                st.session_state[approved_key] = True
                                                st.session_state[rejected_key] = False
                                                st.session_state[manual_select_key] = alt['image_name']
                                                # Track this as recently approved
                                                if 'recently_approved_images' not in st.session_state:
                                                    st.session_state['recently_approved_images'] = {}
                                                st.session_state['recently_approved_images'][module_num] = alt['image_name']
                                                st.success(f"✅ Selected: {alt['image_name']}")
                                                st.rerun()
                                
                                st.markdown("---")
                                st.markdown("**Or select from all available images:**")
                            
                            # Manual selection dropdown with all alternatives
                            available_images = ["None"] + sorted([img for img in uploaded_image_paths.keys() if img not in rejected_images])
                            manual_selection = st.selectbox(
                                "Select a different image:",
                                available_images,
                                key=manual_select_key,
                                index=0
                            )
                            
                            if manual_selection and manual_selection != "None":
                                image_mappings[module_num] = {
                                    "image_name": manual_selection,
                                    "image_path": uploaded_image_paths[manual_selection]
                                }
                                st.image(
                                    uploaded_image_paths[manual_selection],
                                    caption=manual_selection,
                                    width=300
                                )
                                
                                # Button to confirm manual selection
                                if st.button("✅ Confirm Selection", key=f"confirm_manual_{module_num}"):
                                    st.session_state[approved_key] = True
                                    st.session_state[rejected_key] = False
                                    # Track this as recently approved
                                    if 'recently_approved_images' not in st.session_state:
                                        st.session_state['recently_approved_images'] = {}
                                    st.session_state['recently_approved_images'][module_num] = manual_selection
                                    st.rerun()
                        else:
                            # Approval/rejection buttons
                            btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 2])
                            
                            with btn_col1:
                                if st.button("✅ Approve", key=f"approve_{module_num}", type="primary", use_container_width=True):
                                    st.session_state[approved_key] = True
                                    st.session_state[rejected_key] = False
                                    st.rerun()
                            
                            with btn_col2:
                                if st.button("❌ Reject", key=f"reject_{module_num}", use_container_width=True):
                                    st.session_state[rejected_key] = True
                                    st.session_state[approved_key] = False
                                    st.rerun()
                    else:
                        # No match found - allow manual selection
                        st.info("🔍 No automatic match found for this module.")
                        available_images = ["None"] + sorted(list(uploaded_image_paths.keys()))
                        manual_selection = st.selectbox(
                            "Select an image manually:",
                            available_images,
                            key=manual_select_key,
                            index=0
                        )
                        
                        if manual_selection and manual_selection != "None":
                            image_mappings[module_num] = {
                                "image_name": manual_selection,
                                "image_path": uploaded_image_paths[manual_selection]
                            }
                            st.image(
                                uploaded_image_paths[manual_selection],
                                caption=manual_selection,
                                width=300
                            )
        
        # Save images button
        if st.button("💾 Save Images to Course", type="primary", use_container_width=True):
            try:
                # Copy images to assets folder and update course data
                from config import OUTPUT_DIR
                import shutil
                
                assets_dir = OUTPUT_DIR / "assets"
                assets_dir.mkdir(parents=True, exist_ok=True)
                
                for module_num, mapping in image_mappings.items():
                    img_path = mapping["image_path"]
                    img_name = mapping["image_name"]
                    
                    # Find the module
                    module_idx = next((i for i, m in enumerate(modules) if m.get('moduleNumber') == module_num or i+1 == module_num), None)
                    if module_idx is not None:
                        module = modules[module_idx]
                        
                        # Copy image to assets
                        img_ext = Path(img_path).suffix
                        final_img_name = f"module_{module_num}_image{img_ext}"
                        final_img_path = assets_dir / final_img_name
                        shutil.copy2(img_path, final_img_path)
                        
                        # Update module image path
                        module["imagePath"] = str(final_img_path)
                        logger.info(f"Saved image for Module {module_num}: {final_img_path}")
                
                # Update course data
                existing_course_data["modules"] = modules
                st.session_state.course_data = existing_course_data
                
                st.success(f"✅ Successfully saved {len(image_mappings)} image(s) to course!")
                st.balloons()
                
                # Show download options
                st.subheader("📥 Download Course")
                download_xapi_package(existing_course_data)
                
            except Exception as e:
                st.error(f"Error saving images: {e}")
                logger.error(f"Image saving error: {e}", exc_info=True)


if __name__ == "__main__":
    main()

