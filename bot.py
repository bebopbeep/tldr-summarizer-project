"""
Telegram STT Bot - Main entry point.
Transcribes voice messages and videos using Faster-Whisper-XXL.
"""

import logging
import os
import asyncio
from pathlib import Path

from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)

from config import BOT_TOKEN, API_BASE_URL, TEMP_DOWNLOAD_DIR
from handlers import voice_handler, video_handler, settings_handler, mention_handler
from access_control import restricted
from bot_logger import action_logger
from message_tracker import message_tracker

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


@restricted
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    bot_username = (await context.bot.get_me()).username
    welcome_text = f"""👋 **Welcome to the Speech-to-Text Bot!**

I can transcribe voice messages and videos using Faster-Whisper.

**How to use:**
• Reply to a voice message or video and mention me @{bot_username}
• I'll transcribe the audio for you

**Commands:**
/settings - Configure your preferences
/help - Show this help message
"""

    action_logger.log_action("start_command", update.effective_user, update.effective_chat)
    await update.message.reply_text(welcome_text, parse_mode="Markdown")


@restricted
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    help_text = """📖 **Speech-to-Text Bot Help**

**Voice Messages:**
• By default, voice messages are transcribed automatically
• You can disable auto-transcribe in /settings
• Use /textify as a reply to manually transcribe

**Videos:**
• Reply to a video with /textify to transcribe its audio
• Works with regular videos and video notes (round videos)

**Commands:**
• /start - Welcome message
• /settings - Configure preferences
• /textify - Reply to voice/video to transcribe
• /help - This help message

**Tips:**
• Longer files take more time to process
• Clear audio gives better results
• You can set a specific language in settings for better accuracy
"""
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def set_commands(application: Application) -> None:
    """Set bot commands for the menu."""
    commands = [
        BotCommand("start", "Welcome message and quick guide"),
        BotCommand("textify", "Reply to voice/video to transcribe"),
        BotCommand("settings", "Configure your preferences"),
        BotCommand("help", "Show help information"),
    ]
    await application.bot.set_my_commands(commands)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle errors."""
    logger.exception(f"Exception while handling an update: {context.error}")
    
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text(
            "❌ An error occurred while processing your request. Please try again."
        )


def main() -> None:
    """Start the bot."""
    if not BOT_TOKEN:
        print("❌ Error: Bot token not configured!")
        print("Please add your bot token to config.json")
        return
    
    # Ensure temp directory exists
    os.makedirs(TEMP_DOWNLOAD_DIR, exist_ok=True)
    
    # Build application with local API server
    builder = Application.builder().token(BOT_TOKEN)
    
    # Configure for local Bot API server
    if API_BASE_URL and API_BASE_URL != "https://api.telegram.org":
        builder.base_url(f"{API_BASE_URL}/bot")
        builder.base_file_url(f"{API_BASE_URL}/file/bot")
        builder.local_mode(True)
        logger.info(f"Using local Bot API server: {API_BASE_URL}")
    
    application = builder.build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("settings", settings_handler.settings_command))
    
    # Callback query handler for settings buttons
    application.add_handler(CallbackQueryHandler(settings_handler.settings_callback))
    
    # Mention handler - bot transcribes when mentioned as a reply
    # We use TEXT filter and check for bot mention in the handler
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        mention_handler.handle_mention
    ))
    
    # Track voice/video messages for batch transcription
    async def track_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.message:
            message_tracker.add(update.message)
    
    application.add_handler(MessageHandler(
        filters.VOICE | filters.VIDEO | filters.VIDEO_NOTE | filters.AUDIO,
        track_media
    ))
    
    # Error handler
    application.add_error_handler(error_handler)
    
    # Set commands and run
    async def post_init(app: Application) -> None:
        await set_commands(app)
        action_logger.set_bot(app.bot)
        action_logger.log_startup()
        logger.info("Bot commands set successfully")
    
    application.post_init = post_init
    
    logger.info("🚀 Starting bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
