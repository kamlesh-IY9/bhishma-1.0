import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
# load_dotenv() doesn't override existing environment variables by default
# So system/env variables take precedence over .env file values
load_dotenv()

# Base directory
BASE_DIR = Path(__file__).parent

# API Keys
# Priority: 1) System environment variable, 2) .env file (via load_dotenv)
# os.getenv() checks environment variables first, load_dotenv() only sets if not already present
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")  # Used for content generation and TTS
GAMMA_API_KEY = os.getenv("GAMMA_API_KEY", "")
# Note: ELEVENLABS_API_KEY is no longer needed - using Google TTS via Gemini API instead

# Server Configuration
PORT = int(os.getenv("PORT", "8000"))
HOST = os.getenv("HOST", "0.0.0.0")
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# Paths
UPLOADS_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"
LOGS_DIR = BASE_DIR / "logs"

# Create directories if they don't exist
for directory in [UPLOADS_DIR, OUTPUT_DIR, TEMP_DIR, LOGS_DIR]:
    directory.mkdir(exist_ok=True)

# Generation settings
# Module generation settings - generate 4-5 modules by default
MIN_MODULES = 4
MAX_MODULES = 5
QUIZ_QUESTIONS = 10
AUDIO_WPM_MIN = 140
AUDIO_WPM_MAX = 160
AUDIO_WPM_DEFAULT = 150
# Audio duration restrictions removed - no limits on audio length
# Audio can be any length based on content requirements
GENERATION_TIMEOUT = 600  # 10 minutes in seconds

# Gemini Model Configuration
# Options: 'gemini-3-pro-preview' (highest quality), 'gemini-3-flash-preview' (fast, reliable)
# Default to pro for best quality, will fallback to flash automatically if pro fails
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-pro-preview")

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Validate required API keys
if not GEMINI_API_KEY:
    print("Warning: GEMINI_API_KEY not set (required for content generation and TTS)")

