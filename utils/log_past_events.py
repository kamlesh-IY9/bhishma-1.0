"""
Utility script to log past events and errors that occurred before logging was properly set up.
Run this script to document historical issues.
"""
import sys
from pathlib import Path

# Add parent directory to path to import modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.logger import logger, log_error, log_activity
from datetime import datetime

def log_historical_events():
    """Log past events and errors that occurred during development"""
    
    logger.info("=" * 80)
    logger.info("HISTORICAL EVENT LOG - Documenting past issues and errors")
    logger.info("=" * 80)
    
    # Log app startup
    log_activity("Application initialized", {
        "timestamp": datetime.now().isoformat(),
        "note": "Historical log entry"
    })
    
    # Document past errors encountered during development
    past_errors = [
        {
            "error_type": "ImportError",
            "error_message": "cannot import name 'dotenv' from 'dotenv'",
            "file": "config.py",
            "fix": "Installed python-dotenv package",
            "timestamp": "Development phase"
        },
        {
            "error_type": "ImportError",
            "error_message": "cannot import name 'generate' from 'elevenlabs'",
            "file": "services/elevenlabs_service.py",
            "fix": "Updated to use ElevenLabs client API (version 2.25.0)",
            "timestamp": "Development phase"
        },
        {
            "error_type": "ImportError",
            "error_message": "cannot import name 'ElevenLabs' from 'elevenlabs'",
            "file": "services/elevenlabs_service.py",
            "fix": "Upgraded elevenlabs package from 0.2.27 to 2.25.0 in venv",
            "timestamp": "Development phase"
        },
        {
            "error_type": "OSError",
            "error_message": "[WinError 126] The specified module could not be found. Error loading c10.dll",
            "file": "utils/document_processor.py",
            "fix": "Made whisper imports lazy to avoid PyTorch DLL loading at startup",
            "timestamp": "Development phase"
        },
        {
            "error_type": "NameError",
            "error_message": "name 'List' is not defined",
            "file": "generators/xapi_generator.py",
            "fix": "Added List to typing imports",
            "timestamp": "Development phase"
        },
        {
            "error_type": "TypeError",
            "error_message": "'handle' must be a _ThreadHandle",
            "file": "watchdog file watcher",
            "fix": "Upgraded watchdog from 3.0.0 to 6.0.0 for Python 3.13 compatibility",
            "timestamp": "Development phase"
        },
        {
            "error_type": "Dependency Issues",
            "error_message": "Pillow build failures, numpy conflicts, pydantic Rust compilation",
            "file": "requirements.txt",
            "fix": "Updated versions: pillow>=10.2.0,<12.0, numpy<2, pydantic>=2.9.0",
            "timestamp": "Development phase"
        }
    ]
    
    for error in past_errors:
        log_error(
            Exception(f"{error['error_type']}: {error['error_message']}"),
            context={
                "file": error['file'],
                "fix_applied": error['fix'],
                "timestamp": error['timestamp'],
                "historical": True
            }
        )
    
    # Log setup activities
    setup_activities = [
        {
            "activity": "Project initialized from JavaScript to Python",
            "details": "Migrated entire codebase from Node.js to Python/Streamlit"
        },
        {
            "activity": "Virtual environment setup",
            "details": "Created venv and installed all dependencies"
        },
        {
            "activity": "API keys configured",
            "details": "Set up Gemini, Gamma, and ElevenLabs API keys"
        },
        {
            "activity": "Directory structure created",
            "details": "Created uploads, output, temp, and logs directories"
        },
        {
            "activity": "Streamlit UI implemented",
            "details": "Created multi-page Streamlit application with course generation interface"
        },
        {
            "activity": "Logging system implemented",
            "details": "Set up structured JSON logging to logs/ directory"
        },
        {
            "activity": "Course editing feature added",
            "details": "Implemented multi-select dropdown for partial course regeneration"
        },
        {
            "activity": "Tone selection enhanced",
            "details": "Changed from single selectbox to multiselect for multiple tone combinations"
        }
    ]
    
    for activity in setup_activities:
        log_activity(activity["activity"], {
            "details": activity["details"],
            "timestamp": datetime.now().isoformat(),
            "historical": True
        })
    
    logger.info("=" * 80)
    logger.info("Historical event logging complete")
    logger.info("=" * 80)
    
    print("\n✅ Historical events have been logged successfully!")
    print(f"📁 Check logs in: {Path(__file__).parent.parent / 'logs'}")
    print("   - course_generator.log (all logs)")
    print("   - error.log (errors only)")

if __name__ == "__main__":
    log_historical_events()

