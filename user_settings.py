"""
User settings storage.
Persists user preferences to a JSON file.
"""

import json
from pathlib import Path
from typing import Any, Optional
from threading import Lock

from config import USER_SETTINGS_FILE


# Default settings for new users
DEFAULT_USER_SETTINGS = {
    "auto_voice_transcribe": False,  # Only transcribe when /textify is used
    "language": None,  # None = auto-detect
    "model": None,  # None = use default from config
}


class UserSettingsManager:
    """Thread-safe manager for user settings."""
    
    def __init__(self, settings_file: Path = USER_SETTINGS_FILE):
        self.settings_file = settings_file
        self._lock = Lock()
        self._settings: dict[int, dict] = {}
        self._load()
    
    def _load(self) -> None:
        """Load settings from file."""
        if self.settings_file.exists():
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Convert string keys back to int (JSON doesn't support int keys)
                    self._settings = {int(k): v for k, v in data.items()}
            except (json.JSONDecodeError, ValueError):
                self._settings = {}
        else:
            self._settings = {}
    
    def _save(self) -> None:
        """Save settings to file."""
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(self._settings, f, indent=2, ensure_ascii=False)
    
    def get(self, user_id: int, key: Optional[str] = None) -> Any:
        """
        Get user settings or a specific setting.
        
        Args:
            user_id: Telegram user ID
            key: Specific setting key, or None for all settings
        
        Returns:
            Setting value, dict of all settings, or default if not found
        """
        with self._lock:
            user_settings = self._settings.get(user_id, DEFAULT_USER_SETTINGS.copy())
            
            if key is None:
                # Return all settings with defaults filled in
                result = DEFAULT_USER_SETTINGS.copy()
                result.update(user_settings)
                return result
            
            return user_settings.get(key, DEFAULT_USER_SETTINGS.get(key))
    
    def set(self, user_id: int, key: str, value: Any) -> None:
        """
        Set a user setting.
        
        Args:
            user_id: Telegram user ID
            key: Setting key
            value: Setting value
        """
        with self._lock:
            if user_id not in self._settings:
                self._settings[user_id] = DEFAULT_USER_SETTINGS.copy()
            
            self._settings[user_id][key] = value
            self._save()
    
    def toggle(self, user_id: int, key: str) -> bool:
        """
        Toggle a boolean setting.
        
        Args:
            user_id: Telegram user ID
            key: Setting key (must be boolean)
        
        Returns:
            New value after toggle
        """
        current = self.get(user_id, key)
        new_value = not current
        self.set(user_id, key, new_value)
        return new_value
    
    def reset(self, user_id: int) -> None:
        """Reset user settings to defaults."""
        with self._lock:
            self._settings[user_id] = DEFAULT_USER_SETTINGS.copy()
            self._save()


# Global instance
user_settings = UserSettingsManager()
