"""
Access control module.
Restricts bot usage to specific users and groups.
"""

import json
import logging
from pathlib import Path
from functools import wraps
from typing import Callable, Any

from telegram import Update
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)

# Access control file path
ACCESS_CONTROL_FILE = Path(__file__).parent / "access_control.json"


def load_access_control() -> dict:
    """Load access control settings from JSON file."""
    if not ACCESS_CONTROL_FILE.exists():
        logger.warning(f"Access control file not found: {ACCESS_CONTROL_FILE}")
        return {"allowed_user_ids": [], "allowed_group_ids": []}
    
    try:
        with open(ACCESS_CONTROL_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "allowed_user_ids": data.get("allowed_user_ids", []),
                "allowed_group_ids": data.get("allowed_group_ids", []),
            }
    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"Error loading access control file: {e}")
        return {"allowed_user_ids": [], "allowed_group_ids": []}


def reload_access_control() -> None:
    """Reload access control settings from file."""
    global _access_control
    _access_control = load_access_control()
    logger.info(f"Access control reloaded: {len(_access_control['allowed_user_ids'])} users, "
                f"{len(_access_control['allowed_group_ids'])} groups")


# Load on module import
_access_control = load_access_control()


def is_user_allowed(user_id: int) -> bool:
    """Check if a user is in the allowed list."""
    return user_id in _access_control["allowed_user_ids"]


def is_group_allowed(chat_id: int) -> bool:
    """Check if a group/chat is in the allowed list."""
    return chat_id in _access_control["allowed_group_ids"]


def is_authorized(update: Update) -> bool:
    """
    Check if the update is from an authorized user/group.
    
    Access is granted if:
    - User is in allowed_user_ids (works anywhere), OR
    - Chat is in allowed_group_ids (any user in that group)
    
    Returns:
        True if authorized, False otherwise
    """
    user_id = update.effective_user.id if update.effective_user else None
    chat_id = update.effective_chat.id if update.effective_chat else None
    chat_type = update.effective_chat.type if update.effective_chat else None
    
    # Check if user is allowed (works in any chat)
    if user_id and is_user_allowed(user_id):
        return True
    
    # Check if group is allowed (for group/supergroup chats)
    if chat_type in ("group", "supergroup") and chat_id and is_group_allowed(chat_id):
        return True
    
    # Check private chat - user must be in allowed list
    if chat_type == "private" and user_id and is_user_allowed(user_id):
        return True
    
    return False


def restricted(func: Callable) -> Callable:
    """
    Decorator to restrict handler to authorized users/groups only.
    
    Usage:
        @restricted
        async def my_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
            ...
    """
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs) -> Any:
        if not is_authorized(update):
            user_id = update.effective_user.id if update.effective_user else "unknown"
            chat_id = update.effective_chat.id if update.effective_chat else "unknown"
            logger.warning(f"Unauthorized access attempt: user={user_id}, chat={chat_id}")
            
            # Silently ignore unauthorized users (don't reveal bot exists)
            # Alternatively, you can send a message:
            # await update.effective_message.reply_text("⛔ You are not authorized to use this bot.")
            return None
        
        return await func(update, context, *args, **kwargs)
    
    return wrapper


def get_access_info() -> str:
    """Get formatted info about current access control settings."""
    users = _access_control["allowed_user_ids"]
    groups = _access_control["allowed_group_ids"]
    
    return (
        f"**Access Control:**\n"
        f"• Allowed users: {len(users)} ({', '.join(map(str, users)) if users else 'none'})\n"
        f"• Allowed groups: {len(groups)} ({', '.join(map(str, groups)) if groups else 'none'})"
    )
