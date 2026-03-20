"""
Bot activity logger.
Logs user actions and errors to a file and optionally to a Telegram group.
"""

import logging
import json
import os
from datetime import datetime
from typing import Optional, Union

from telegram import User, Chat, Bot

from config import LOGGING_CONFIG

logger = logging.getLogger(__name__)

# Load logging config
LOG_FILE_PATH = LOGGING_CONFIG.get("log_file_path", "logs/bot.log")
LOG_GROUP_ID = LOGGING_CONFIG.get("log_group_id")


class ActionLogger:
    """Logs bot actions to file and Telegram group."""
    
    def __init__(self):
        self._bot: Optional[Bot] = None
        self._setup_file_logging()
        
    def set_bot(self, bot: Bot) -> None:
        """Set the bot instance for sending log messages."""
        self._bot = bot
        
    def _setup_file_logging(self) -> None:
        """Configure file logging."""
        # Ensure log directory exists
        log_dir = os.path.dirname(LOG_FILE_PATH)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
            
        # Create a separate logger for actions
        self.logger = logging.getLogger("stt_bot")
        self.logger.setLevel(logging.INFO)
        
        # File handler
        file_handler = logging.FileHandler(LOG_FILE_PATH, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        ))
        self.logger.addHandler(file_handler)
        
        logger.info(f"Log file: {LOG_FILE_PATH}")
        if LOG_GROUP_ID:
            logger.info(f"Log group: {LOG_GROUP_ID}")
            
    def _format_user(self, user: Optional[User]) -> str:
        """Format user info for logging."""
        if not user:
            return "Unknown"
        return f"{user.full_name} (ID: {user.id})"
        
    def _format_chat(self, chat: Optional[Chat]) -> str:
        """Format chat info for logging."""
        if not chat:
            return "Unknown"
        
        if chat.type == "private":
            return f"Private chat (ID: {chat.id})"
        else:
            title = chat.title or "Unknown group"
            return f"{title} (ID: {chat.id})"
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        if not text:
            return ""
        return (
            str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
    
    def log_action(
        self,
        action: str,
        user: Optional[User],
        chat: Optional[Chat],
        details: str = None
    ) -> None:
        """
        Log an action.
        
        Args:
            action: Name of the action (e.g., "transcribe_voice")
            user: Telegram User object
            chat: Telegram Chat object
            details: Optional details string
        """
        user_str = self._format_user(user)
        chat_str = self._format_chat(chat)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Log to file
        log_message = f"ACTION: {action} | USER: {user_str} | CHAT: {chat_str}"
        if details:
            log_message += f" | DETAILS: {details}"
        self.logger.info(log_message)
        
        # Log to Telegram group if configured
        if LOG_GROUP_ID and self._bot:
            self._send_to_group(action, user_str, chat_str, details, timestamp)
            
    def _send_to_group(
        self,
        action: str,
        user_str: str,
        chat_str: str,
        details: Optional[str],
        timestamp: str,
        is_error: bool = False
    ) -> None:
        """Send log message to Telegram group (async-safe)."""
        import asyncio
        
        # Escape HTML special characters
        user_str = self._escape_html(user_str)
        chat_str = self._escape_html(chat_str)
        action = self._escape_html(action)
        details = self._escape_html(details) if details else None
        
        if is_error:
            emoji = "❌"
            title = "Bot Error"
        else:
            emoji = "📋"
            title = "Bot Activity Log"
        
        message = (
            f"{emoji} <b>{title}</b>\n\n"
            f"🕐 <b>Time:</b> {timestamp}\n"
            f"👤 <b>User:</b> {user_str}\n"
            f"💬 <b>Chat:</b> {chat_str}\n"
            f"⚡ <b>Action:</b> {action}"
        )
        if details:
            message += f"\n📝 <b>Details:</b> {details}"
        
        try:
            # Schedule the message send in the event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.create_task(self._async_send(message))
            else:
                loop.run_until_complete(self._async_send(message))
        except Exception as e:
            self.logger.warning(f"Failed to send log to group: {e}")
            
    async def _async_send(self, message: str) -> None:
        """Async method to send message to log group."""
        try:
            await self._bot.send_message(
                chat_id=LOG_GROUP_ID,
                text=message,
                parse_mode="HTML"
            )
        except Exception as e:
            self.logger.warning(f"Failed to send log to group: {e}")
            
    def log_error(self, error: str, user=None, chat=None) -> None:
        """Log an error with context and send to log group."""
        user_str = self._format_user(user) if user else "N/A"
        chat_str = self._format_chat(chat) if chat else "N/A"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        log_message = f"ERROR: {error} | USER: {user_str} | CHAT: {chat_str}"
        self.logger.error(log_message)
        
        # Send to Telegram group if configured
        if LOG_GROUP_ID and self._bot:
            self._send_to_group("ERROR", user_str, chat_str, error, timestamp, is_error=True)
    
    def log_startup(self) -> None:
        """Log bot startup."""
        self.logger.info("BOT STARTED")
        if LOG_GROUP_ID and self._bot:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._send_to_group("STARTUP", "System", "N/A", "Bot started successfully", timestamp)


# Global logger instance
action_logger = ActionLogger()
