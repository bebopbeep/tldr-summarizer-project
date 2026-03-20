"""
Voice message handler.
Handles automatic transcription of voice messages based on user settings.
"""

import os
import logging
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from config import TEMP_DOWNLOAD_DIR, API_BASE_URL
from user_settings import user_settings
from transcriber import transcribe, format_transcription
from access_control import restricted
from bot_logger import action_logger

logger = logging.getLogger(__name__)


@restricted
async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle incoming voice messages.
    Auto-transcribes if user has auto_voice_transcribe enabled.
    """
    user_id = update.effective_user.id
    message = update.message
    
    # Check if auto-transcribe is enabled for this user
    if not user_settings.get(user_id, "auto_voice_transcribe"):
        logger.info(f"Auto-transcribe disabled for user {user_id}, skipping voice message")
        return
    
    await transcribe_voice_message(message, context, user_id)


async def transcribe_voice_message(message, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    """
    Download and transcribe a voice message.
    
    Args:
        message: Telegram message containing voice
        context: Bot context
        user_id: User ID for settings lookup
    """
    voice = message.voice
    
    # Send processing indicator
    processing_msg = await message.reply_text("🎤 Transcribing voice message...")
    
    file_path = None
    try:
        # Get file info
        file = await context.bot.get_file(voice.file_id)
        
        # Check if using local mode (file_path is absolute local path)
        is_local_mode = API_BASE_URL and API_BASE_URL != "https://api.telegram.org"
        
        if is_local_mode and file.file_path and os.path.isabs(file.file_path):
            # Local mode: file_path is the actual local path
            file_path = file.file_path
            logger.info(f"Using local file path: {file_path}")
            needs_cleanup = False
        else:
            # Download to temp directory
            file_path = os.path.join(TEMP_DOWNLOAD_DIR, f"voice_{voice.file_unique_id}.ogg")
            await file.download_to_drive(file_path)
            logger.info(f"Downloaded voice to: {file_path}")
            needs_cleanup = True
        
        # Get user's language preference
        language = user_settings.get(user_id, "language")
        model = user_settings.get(user_id, "model")
        
        # Transcribe
        text = transcribe(file_path, language=language, model=model)
        
        # Get author name
        author = message.from_user
        author_name = author.full_name if author else None
        
        formatted = format_transcription(text, author_name=author_name)
        
        # Log the action
        duration = voice.duration if voice else 0
        # Log the action
        duration = voice.duration if voice else 0
        action_logger.log_action(
            "voice_transcribe",
            message.from_user,
            message.chat,
            f"Duration: {duration}s, Text length: {len(text)} chars"
        )
        
        # Edit the processing message with result
        await processing_msg.edit_text(formatted, parse_mode="Markdown")
        
    except FileNotFoundError as e:
        action_logger.log_error(f"File not found: {e}", message.from_user, message.chat)
        await processing_msg.edit_text("😕 Uh oh, something went wrong. Please try again.")
    except RuntimeError as e:
        action_logger.log_error(f"Transcription error: {e}", message.from_user, message.chat)
        await processing_msg.edit_text("😕 Uh oh, transcription failed. Please try again.")
    except Exception as e:
        action_logger.log_error(f"Unexpected error: {e}", message.from_user, message.chat)
        await processing_msg.edit_text("😕 Uh oh, something went wrong. Please try again.")
    finally:
        # Cleanup downloaded file (only if we downloaded it)
        if file_path and needs_cleanup and os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Cleaned up temp file: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to cleanup temp file: {e}")
