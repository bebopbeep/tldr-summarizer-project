"""
Settings handler.
Provides user preferences management via inline keyboard.
"""

import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from user_settings import user_settings
from access_control import restricted

logger = logging.getLogger(__name__)

# Language options
LANGUAGES = {
    None: "🌐 Auto-detect",
    "en": "🇬🇧 English",
    "ru": "🇷🇺 Russian",
    "uk": "🇺🇦 Ukrainian",
    "de": "🇩🇪 German",
    "fr": "🇫🇷 French",
    "es": "🇪🇸 Spanish",
    "it": "🇮🇹 Italian",
    "pt": "🇵🇹 Portuguese",
    "pl": "🇵🇱 Polish",
    "ja": "🇯🇵 Japanese",
    "zh": "🇨🇳 Chinese",
    "ko": "🇰🇷 Korean",
}


def get_settings_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Generate settings inline keyboard for user."""
    settings = user_settings.get(user_id)
    
    # Auto-transcribe toggle
    auto_status = "✅" if settings["auto_voice_transcribe"] else "❌"
    auto_text = f"{auto_status} Auto-transcribe voice"
    
    # Current language
    current_lang = settings.get("language")
    lang_display = LANGUAGES.get(current_lang, f"🌐 {current_lang}")
    lang_text = f"🗣️ Language: {lang_display}"
    
    keyboard = [
        [InlineKeyboardButton(auto_text, callback_data="toggle_auto")],
        [InlineKeyboardButton(lang_text, callback_data="show_languages")],
        [InlineKeyboardButton("🔄 Reset to defaults", callback_data="reset_settings")],
    ]
    
    return InlineKeyboardMarkup(keyboard)


def get_language_keyboard() -> InlineKeyboardMarkup:
    """Generate language selection keyboard."""
    keyboard = []
    row = []
    
    for code, name in LANGUAGES.items():
        callback_data = f"lang_{code}" if code else "lang_auto"
        row.append(InlineKeyboardButton(name, callback_data=callback_data))
        
        if len(row) == 2:
            keyboard.append(row)
            row = []
    
    if row:
        keyboard.append(row)
    
    # Back button
    keyboard.append([InlineKeyboardButton("⬅️ Back to settings", callback_data="back_to_settings")])
    
    return InlineKeyboardMarkup(keyboard)


@restricted
async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /settings command."""
    user_id = update.effective_user.id
    settings = user_settings.get(user_id)
    
    text = """⚙️ **Bot Settings**

Configure how the bot handles your messages.

**Current settings:**"""
    
    keyboard = get_settings_keyboard(user_id)
    await update.message.reply_text(text, reply_markup=keyboard, parse_mode="Markdown")


@restricted
async def settings_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle settings button callbacks."""
    query = update.callback_query
    user_id = update.effective_user.id
    
    await query.answer()
    
    if query.data == "toggle_auto":
        # Toggle auto-transcribe
        new_value = user_settings.toggle(user_id, "auto_voice_transcribe")
        status = "enabled ✅" if new_value else "disabled ❌"
        logger.info(f"User {user_id} toggled auto-transcribe: {new_value}")
        
        # Update keyboard
        keyboard = get_settings_keyboard(user_id)
        await query.edit_message_reply_markup(reply_markup=keyboard)
        
    elif query.data == "show_languages":
        # Show language selection
        text = """🗣️ **Select Language**

Choose a language for transcription, or use auto-detect."""
        keyboard = get_language_keyboard()
        await query.edit_message_text(text, reply_markup=keyboard, parse_mode="Markdown")
        
    elif query.data.startswith("lang_"):
        # Set language
        lang_code = query.data[5:]  # Remove "lang_" prefix
        if lang_code == "auto":
            lang_code = None
        
        user_settings.set(user_id, "language", lang_code)
        lang_display = LANGUAGES.get(lang_code, lang_code)
        logger.info(f"User {user_id} set language: {lang_code}")
        
        # Go back to settings
        text = f"""⚙️ **Bot Settings**

✅ Language set to: {lang_display}

**Current settings:**"""
        keyboard = get_settings_keyboard(user_id)
        await query.edit_message_text(text, reply_markup=keyboard, parse_mode="Markdown")
        
    elif query.data == "back_to_settings":
        # Go back to main settings
        text = """⚙️ **Bot Settings**

Configure how the bot handles your messages.

**Current settings:**"""
        keyboard = get_settings_keyboard(user_id)
        await query.edit_message_text(text, reply_markup=keyboard, parse_mode="Markdown")
        
    elif query.data == "reset_settings":
        # Reset to defaults
        user_settings.reset(user_id)
        logger.info(f"User {user_id} reset settings to defaults")
        
        text = """⚙️ **Bot Settings**

✅ Settings reset to defaults.

**Current settings:**"""
        keyboard = get_settings_keyboard(user_id)
        await query.edit_message_text(text, reply_markup=keyboard, parse_mode="Markdown")
