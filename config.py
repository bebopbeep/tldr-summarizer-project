"""
Configuration loader for the Telegram STT Bot.
Loads settings from config.json for security and flexibility.
"""

import json
import os
from pathlib import Path

# Get the directory where this script is located
BASE_DIR = Path(__file__).parent.absolute()
CONFIG_FILE = BASE_DIR / "config.json"


def load_config() -> dict:
    """Load configuration from config.json file."""
    if not CONFIG_FILE.exists():
        return {}
    
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"⚠️ Error reading config.json: {e}")
        return {}


# Load config on import
_config = load_config()

# Export config values
BOT_TOKEN: str = _config.get("bot_token", "")
API_BASE_URL: str = _config.get("api_base_url", "https://api.telegram.org")
WHISPER_EXE_PATH: str = _config.get("whisper_exe_path", "")
FFMPEG_EXE_PATH: str = _config.get("ffmpeg_exe_path", "ffmpeg")
FFPROBE_EXE_PATH: str = _config.get("ffprobe_exe_path", "ffprobe")
TEMP_DOWNLOAD_DIR: str = _config.get("temp_download_dir", "temp_downloads")
DEFAULT_MODEL: str = _config.get("default_model", "medium")
DEFAULT_LANGUAGE: str | None = _config.get("default_language")

# Logging configuration
LOGGING_CONFIG_FILE = BASE_DIR / "logging_config.json"
try:
    if LOGGING_CONFIG_FILE.exists():
        with open(LOGGING_CONFIG_FILE, "r", encoding="utf-8") as f:
            LOGGING_CONFIG = json.load(f)
    else:
        LOGGING_CONFIG = {}
except Exception as e:
    print(f"⚠️ Error loading logging config: {e}")
    LOGGING_CONFIG = {}

# User settings file path
USER_SETTINGS_FILE = BASE_DIR / "user_settings.json"

# Ensure temp directory exists
os.makedirs(TEMP_DOWNLOAD_DIR, exist_ok=True)
