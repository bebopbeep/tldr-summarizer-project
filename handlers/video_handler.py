"""
Video handler.
Handles transcription of videos when /textify command is used.
"""

import os
import logging
from pathlib import Path

from telegram import Update, Message
from telegram.ext import ContextTypes

from config import TEMP_DOWNLOAD_DIR, API_BASE_URL
from user_settings import user_settings
from transcriber import transcribe, format_transcription
from bot_logger import action_logger

logger = logging.getLogger(__name__)


async def transcribe_video_message(message: Message, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    """
    Download and transcribe a video message.
    
    Args:
        message: Telegram message containing video or video_note
        context: Bot context
        user_id: User ID for settings lookup
    """
    # Get video object (either video or video_note)
    video = message.video or message.video_note
    
    if not video:
        logger.warning("No video found in message")
        return
    
    # Send processing indicator
    processing_msg = await message.reply_text("🎬 Extracting and transcribing video audio...")
    
    file_path = None
    needs_cleanup = False
    
    try:
        # Get file info
        file = await context.bot.get_file(video.file_id)
        
        # Determine file extension
        extension = ".mp4"  # Default for videos
        
        # Check if using local mode (file_path is absolute local path)
        is_local_mode = API_BASE_URL and API_BASE_URL != "https://api.telegram.org"
        
        if is_local_mode and file.file_path and os.path.isabs(file.file_path):
            # Local mode: file_path is the actual local path
            file_path = file.file_path
            logger.info(f"Using local file path: {file_path}")
            needs_cleanup = False
        else:
            # Download to temp directory
            file_path = os.path.join(TEMP_DOWNLOAD_DIR, f"video_{video.file_unique_id}{extension}")
            await file.download_to_drive(file_path)
            logger.info(f"Downloaded video to: {file_path}")
            needs_cleanup = True
        
        # Get user's language preference
        language = user_settings.get(user_id, "language")
        model = user_settings.get(user_id, "model")
        
        # Transcribe (faster-whisper-xxl handles video files directly)
        text = transcribe(file_path, language=language, model=model)
        
        # Get author name
        author = message.from_user
        author_name = author.full_name if author else None
        
        formatted = format_transcription(text, author_name=author_name)
        
        # Log the action
        duration = video.duration if video else 0
        # Log the action
        duration = video.duration if video else 0
        action_logger.log_action(
            "video_transcribe",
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
