# Changelog

## [2026-02-09] - Fixes & Improvements

### Fixed
- **JSON Truncation Error:** Fixed "Unterminated string" error during quiz generation by increasing `max_output_tokens` to 8192 and enabling JSON mode in Gemini API calls.
- **Dependency Issues:** Removed incompatible `pyaudioop` package from `requirements.txt` to fix installation on Python 3.10.
- **Missing Module:** Restored missing `utils/` directory to fix `ModuleNotFoundError`.
- **Run Script:** Created `run.sh` for easy one-click startup on Linux.

### Added
- **MAINTENANCE.md:** added comprehensive guide for running and maintaining the project.
