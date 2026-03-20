"""
Message tracker.
Stores voice/video messages for batch transcription with persistent storage.
"""

import json
import logging
from collections import deque
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)

# Maximum messages to track per chat
MAX_MESSAGES_PER_CHAT = 500

# Path to save message history
HISTORY_FILE = Path(__file__).parent / "message_history.json"


@dataclass
class TrackedMessage:
    """A tracked voice/video message."""
    message_id: int
    chat_id: int
    user_id: int
    user_name: str  # Full name of the user
    message_type: str  # 'voice', 'video', 'video_note', 'audio'
    timestamp: str  # ISO format string for JSON serialization
    file_id: str
    file_name: Optional[str] = None # Original file name, if available
    duration: Optional[int] = None


class MessageTracker:
    """
    Tracks voice/video messages per chat with persistent storage.
    Messages are saved to a JSON file and loaded on startup.
    """
    
    def __init__(self, max_per_chat: int = MAX_MESSAGES_PER_CHAT):
        self._messages: Dict[int, List[TrackedMessage]] = {}
        self._max_per_chat = max_per_chat
        self._load()
    
    def _load(self) -> None:
        """Load message history from file."""
        if not HISTORY_FILE.exists():
            logger.info("No message history file found, starting fresh")
            return
        
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            for chat_id_str, messages in data.items():
                chat_id = int(chat_id_str)
                # Handle legacy records without file_name
                self._messages[chat_id] = [
                    TrackedMessage(**{k: v for k, v in msg.items() if k in TrackedMessage.__annotations__})
                    for msg in messages
                ]
            
            total = sum(len(msgs) for msgs in self._messages.values())
            logger.info(f"Loaded {total} messages from history ({len(self._messages)} chats)")
            
        except Exception as e:
            logger.error(f"Failed to load message history: {e}")
    
    def _save(self) -> None:
        """Save message history to file."""
        try:
            data = {}
            for chat_id, messages in self._messages.items():
                # Keep only last max_per_chat messages
                messages = messages[-self._max_per_chat:]
                data[str(chat_id)] = [asdict(msg) for msg in messages]
            
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error(f"Failed to save message history: {e}")
    
    def add(self, message) -> None:
        """
        Track a voice/video message.
        
        Args:
            message: Telegram Message object
        """
        chat_id = message.chat.id
        user = message.from_user
        
        file_name = None
        
        # Determine message type and get file info
        if message.voice:
            msg_type = "voice"
            file_id = message.voice.file_id
            duration = message.voice.duration
        elif message.video:
            msg_type = "video"
            file_id = message.video.file_id
            duration = message.video.duration
            file_name = message.video.file_name
        elif message.video_note:
            msg_type = "video_note"
            file_id = message.video_note.file_id
            duration = message.video_note.duration
        elif message.audio:
            msg_type = "audio"
            file_id = message.audio.file_id
            duration = message.audio.duration
            file_name = message.audio.file_name
        else:
            return  # Not a trackable message type
        
        tracked = TrackedMessage(
            message_id=message.message_id,
            chat_id=chat_id,
            user_id=user.id if user else 0,
            user_name=user.full_name if user else "Unknown",
            message_type=msg_type,
            timestamp=datetime.now().isoformat(),
            file_id=file_id,
            file_name=file_name,
            duration=duration
        )
        
        # Initialize list for chat if needed
        if chat_id not in self._messages:
            self._messages[chat_id] = []
        
        self._messages[chat_id].append(tracked)
        
        # Trim to max size
        if len(self._messages[chat_id]) > self._max_per_chat:
            self._messages[chat_id] = self._messages[chat_id][-self._max_per_chat:]
        
        # Save to file
        self._save()
        
        logger.debug(f"Tracked {msg_type} message from {tracked.user_name} in chat {chat_id}")
    
    def get_recent(
        self,
        chat_id: int,
        count: int = 5,
        user_name: Optional[str] = None
    ) -> List[TrackedMessage]:
        """
        Get recent tracked messages from a chat.
        
        Args:
            chat_id: The chat to get messages from
            count: Maximum number of messages to return
            user_name: Optional - filter by user name (case-insensitive partial match)
        
        Returns:
            List of TrackedMessage, newest first
        """
        if chat_id not in self._messages:
            return []
        
        messages = list(self._messages[chat_id])
        
        # Filter by user name if specified
        if user_name:
            user_name_lower = user_name.lower()
            messages = [
                m for m in messages 
                if user_name_lower in m.user_name.lower()
            ]
        
        # Return newest first, limited by count
        messages.reverse()
        return messages[:count]
    
    def get_stats(self, chat_id: int) -> dict:
        """Get tracking stats for a chat."""
        if chat_id not in self._messages:
            return {"total": 0, "users": {}}
        
        messages = list(self._messages[chat_id])
        users = {}
        for m in messages:
            if m.user_name not in users:
                users[m.user_name] = 0
            users[m.user_name] += 1
        
        return {
            "total": len(messages),
            "users": users
        }


# Global message tracker instance
message_tracker = MessageTracker()
