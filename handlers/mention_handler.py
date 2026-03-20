"""
Mention handler.
Handles bot mentions for transcription requests.
"""

import logging
import re

from telegram import Update, Message
from telegram.ext import ContextTypes

from handlers.voice_handler import transcribe_voice_message
from handlers.video_handler import transcribe_video_message
from access_control import restricted
from bot_logger import action_logger

logger = logging.getLogger(__name__)


@restricted
async def handle_mention(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle messages where bot is mentioned.
    Supports:
    - Reply to voice/video and mention bot → transcribe that message
    - @bot 5 → transcribe last 5 voice/video messages
    - @bot 5 John → transcribe last 5 voice/video messages from John
    """
    message = update.message
    if not message:
        return

    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    # Check if bot was mentioned in the message
    bot_username = (await context.bot.get_me()).username
    if not message.text or f"@{bot_username}" not in message.text:
        # Bot was not mentioned - ignore this message
        return
    
    # Extract the text after the bot mention
    mention_pattern = f"@{bot_username}"
    try:
        text_parts = message.text.split(mention_pattern, 1)
        if len(text_parts) > 1:
            text_after_mention = text_parts[-1].strip()
        else:
            text_after_mention = ""
            
        logger.info(f"Mention received from User {user_id} in Chat {chat_id}. Text after mention: '{text_after_mention}'")
    except Exception as e:
        logger.error(f"Error parsing mention text from User {user_id}: {e}")
        return
    
    # Check if there's a number (batch transcription request)
    batch_match = re.match(r"(\d+)\s*(.*)", text_after_mention)
    
    if batch_match:
        # Batch transcription: @bot 5 or @bot 5 John
        count = int(batch_match.group(1))
        user_filter = batch_match.group(2).strip() or None
        
        logger.info(f"Batch transcription requested: {count} messages, user filter: {user_filter}")
        await handle_batch_transcription(message, context, user_id, chat_id, count, user_filter)
        return
    
    # Check if this is a reply to another message (single transcription)
    if message.reply_to_message:
        replied_msg = message.reply_to_message
        
        # Log the mention
        logger.info(f"Bot mentioned by user {user_id}, checking replied message (ID: {replied_msg.message_id})...")
        
        # Check what type of message was replied to
        if replied_msg.voice:
            logger.info(f"User {user_id} requested voice transcription via mention")
            await transcribe_voice_message(replied_msg, context, user_id)
            return
            
        elif replied_msg.video or replied_msg.video_note:
            logger.info(f"User {user_id} requested video transcription via mention")
            await transcribe_video_message(replied_msg, context, user_id)
            return
            
        elif replied_msg.audio:
            # Handle audio files
            logger.info(f"User {user_id} requested audio file transcription via mention")
            await transcribe_audio_file(replied_msg, context, user_id)
            return
            
        elif replied_msg.document:
            # Check if document is audio/video
            mime_type = replied_msg.document.mime_type or ""
            if mime_type.startswith("audio/") or mime_type.startswith("video/"):
                logger.info(f"User {user_id} requested document transcription via mention (mime: {mime_type})")
                await transcribe_document_file(replied_msg, context, user_id)
                return
            else:
                logger.info(f"User {user_id} replied to a document with unsupported mime type: {mime_type}")
                # We optionally reply here to be helpful, or we could settle for silence.
                # The user asked to remove "names system" which likely means "stop replying to everything".
                # But explicit failure on a document reply usually expects feedback.
                # However, for consistency with "random message" request, let's keep it silent or minimal.
                # I'll keep the reply only if it's explicitly a document but wrong type, 
                # but I will NOT reply if it's just text.
                pass
        
        else:
            logger.info(f"User {user_id} replied to a message that is not media. Ignoring.")
            pass
            
    else:
        # Not a reply and no number - previously this sent help text.
        # NOW: We just log and ignore.
        logger.info(f"Ignored mention from User {user_id}: No batch number and not a reply to media.")
        return

async def transcribe_audio_file(message: Message, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    """Transcribe an audio file."""
    import os
    from config import TEMP_DOWNLOAD_DIR, API_BASE_URL
    from user_settings import user_settings
    from transcriber import transcribe, format_transcription
    
    audio = message.audio
    processing_msg = await message.reply_text("🎵 Transcribing audio...")
    
    file_path = None
    
    try:
        file = await context.bot.get_file(audio.file_id)
        
        ext = os.path.splitext(audio.file_name or "audio.mp3")[1] or ".mp3"
        file_path = os.path.join(TEMP_DOWNLOAD_DIR, f"audio_{audio.file_unique_id}{ext}")
        await file.download_to_drive(file_path)
        
        language = user_settings.get(user_id, "language")
        model = user_settings.get(user_id, "model")
        
        text = transcribe(file_path, language=language, model=model)
        
        author = message.from_user
        author_name = author.full_name if author else None
        
        formatted = format_transcription(text, author_name=author_name)
        
        # Log the action
        action_logger.log_action(
            "audio_transcribe",
            message.from_user,
            message.chat,
            f"Text length: {len(text)} chars"
        )
        
        await processing_msg.edit_text(formatted, parse_mode="Markdown")
        
    except Exception as e:
        action_logger.log_error(f"Audio transcription error: {e}", message.from_user, message.chat)
        await processing_msg.edit_text("😕 Uh oh, transcription failed. Please try again.")
    finally:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass


async def transcribe_document_file(message: Message, context: ContextTypes.DEFAULT_TYPE, user_id: int) -> None:
    """Transcribe a document that is audio/video."""
    import os
    from config import TEMP_DOWNLOAD_DIR, API_BASE_URL
    from user_settings import user_settings
    from transcriber import transcribe, format_transcription
    
    document = message.document
    processing_msg = await message.reply_text("📄 Transcribing...")
    
    file_path = None
    
    try:
        file = await context.bot.get_file(document.file_id)

        ext = os.path.splitext(document.file_name or "file")[1] or ""
        file_path = os.path.join(TEMP_DOWNLOAD_DIR, f"doc_{document.file_unique_id}{ext}")
        await file.download_to_drive(file_path)

        language = user_settings.get(user_id, "language")
        model = user_settings.get(user_id, "model")
        
        text = transcribe(file_path, language=language, model=model)
        
        author = message.from_user
        author_name = author.full_name if author else None
        
        formatted = format_transcription(text, author_name=author_name)
        
        # Log the action
        action_logger.log_action(
            "document_transcribe",
            message.from_user,
            message.chat,
            f"Text length: {len(text)} chars"
        )
        
        await processing_msg.edit_text(formatted, parse_mode="Markdown")
        
    except Exception as e:
        action_logger.log_error(f"Document transcription error: {e}", message.from_user, message.chat)
        await processing_msg.edit_text("😕 Uh oh, transcription failed. Please try again.")
    finally:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass


async def handle_batch_transcription(
    message: Message,
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    chat_id: int,
    count: int,
    user_filter: str = None
) -> None:
    """
    Handle batch transcription request.
    Transcribes the last N voice/video messages, optionally filtered by user name.
    Uses concatenation strategy for efficiency and context.
    """
    import os
    import math
    from message_tracker import message_tracker
    from user_settings import user_settings
    from transcriber import transcribe_with_segments
    from config import TEMP_DOWNLOAD_DIR, API_BASE_URL
    from audio_utils import get_duration, concatenate_files
    
    # Limit count to reasonable number
    count = min(count, 10)
    
    # Get tracked messages
    tracked = message_tracker.get_recent(chat_id, count, user_filter)
    
    if not tracked:
        if user_filter:
            await message.reply_text(
                f"❌ No voice/video messages found from '{user_filter}'.\n"
                "Note: I can only find messages received while I was running.",
                parse_mode="Markdown"
            )
        else:
            await message.reply_text(
                "❌ No voice/video messages found.\n"
                "Note: I can only find messages received while I was running.",
                parse_mode="Markdown"
            )
        return
    
    # Send processing message
    user_info = f" from {user_filter}" if user_filter else ""
    processing_msg = await message.reply_text(
        f"🎯 Catching up on {len(tracked)} message(s){user_info}...",
        parse_mode="Markdown"
    )
    
    # Sort chronological: oldest first
    tracked.reverse()
    
    downloaded_files = []
    temp_files_to_cleanup = [] # all intermediate files
    
    try:
        # 1. Download all files
        for msg in tracked:
            file_path = None
            try:
                file = await context.bot.get_file(msg.file_id)
                
                # Always download the file to avoid path issues with local bot API servers
                ext = ".oga"  # Voice messages are opus in ogg container
                if msg.message_type == "video" or msg.message_type == "video_note":
                    ext = ".mp4"
                elif msg.message_type == "audio":
                    if msg.file_name:
                        ext = os.path.splitext(msg.file_name)[1] or ".mp3"
                    else:
                        ext = ".mp3" # fallback for audio

                file_path = os.path.join(TEMP_DOWNLOAD_DIR, f"batch_{msg.message_id}_{msg.file_id[:5]}{ext}")
                await file.download_to_drive(file_path)
                temp_files_to_cleanup.append(file_path)
                
                downloaded_files.append({
                    "msg": msg,
                    "path": file_path,
                    "duration": 0.0 # to be filled
                })
            except Exception as e:
                logger.error(f"Failed to download message {msg.message_id}: {e}")
                if file_path and os.path.exists(file_path):
                    temp_files_to_cleanup.append(file_path) # Ensure cleanup
                # Continue with others
        
        if not downloaded_files:
            await processing_msg.edit_text("❌ Failed to download any messages.")
            return

        # 2. Get exact durations and build time map
        current_time_offset = 0.0
        time_map = [] # [{"user": "Bob", "start": 0.0, "end": 4.5}]
        silence_duration = 1.0
        valid_files_for_concat = []
        
        for item in downloaded_files:
            try:
                duration = get_duration(item["path"])
                if duration <= 0.1:
                    logger.warning(f"Skipping empty file: {item['path']}")
                    continue
                    
                item["duration"] = duration
                
                # Record time window for this user
                start_time = current_time_offset
                end_time = start_time + duration
                
                time_map.append({
                    "user": item["msg"].user_name,
                    "start": start_time,
                    "end": end_time,
                    "msg": item["msg"]
                })
                
                valid_files_for_concat.append(item["path"])
                
                # Advance time: duration + silence
                current_time_offset = end_time + silence_duration
                
            except Exception as e:
                logger.error(f"Error checking duration for {item['path']}: {e}", exc_info=True)
        
        if not valid_files_for_concat:
            await processing_msg.edit_text("❌ Could not process audio files (duration check failed).")
            return

        # 3. Concatenate
        batch_id = f"batch_combined_{message.message_id}_{len(downloaded_files)}"
        concat_output_path = os.path.join(TEMP_DOWNLOAD_DIR, f"{batch_id}.mp3")
        temp_files_to_cleanup.append(concat_output_path)
        
        await processing_msg.edit_text(f"🔄 Merging {len(valid_files_for_concat)} audio files...")
        
        try:
            concatenate_files(valid_files_for_concat, concat_output_path, silence_duration)
        except Exception as e:
            logger.error(f"Concatenation failed: {e}")
            await processing_msg.edit_text("❌ Failed to merge audio files.")
            return

        # 4. Transcribe
        await processing_msg.edit_text("✍️ Transcribing combined audio...")
        
        language = user_settings.get(user_id, "language")
        model = user_settings.get(user_id, "model")

        # Calculate dynamic timeout
        total_duration = get_duration(concat_output_path)
        dynamic_timeout = max(600, int(total_duration * 2 + 60)) # 2x duration + 60s buffer, min 10 mins
        logger.info(f"Dynamic timeout set to {dynamic_timeout}s for audio of {total_duration:.1f}s")

        segments = transcribe_with_segments(concat_output_path, language, model, timeout=dynamic_timeout)
        
        # 5. Map segments to users
        # Group text by user blocks
        mapped_transcript = []
        
        # Helper to find owner of a segment
        def find_owner(seg_center):
            for slot in time_map:
                # Check if center time is within [start - grace, end + grace]
                # We use a small grace period for drift, but silence buffer helps.
                if slot["start"] <= seg_center <= slot["end"] + 0.5:
                    return slot
            return None
            
        current_block = {"user": None, "text": []}
        
        for seg in segments:
            # We use the center of the segment to determine ownership
            # This is robust against start/end drifting into silence
            seg_center = (seg["start"] + seg["end"]) / 2
            
            owner = find_owner(seg_center)
            
            if not owner:
                # Could be silence or hallucination. Ignore or append to prev?
                # If it's close to silence, ignore.
                continue
                
            user_name = owner["user"]
            
            if user_name != current_block["user"]:
                # Push previous block
                if current_block["user"]:
                    mapped_transcript.append(current_block)
                # Start new block
                current_block = {"user": user_name, "text": [seg["text"]]}
            else:
                # Append to current block
                current_block["text"].append(seg["text"])
        
        # Push final block
        if current_block["user"]:
            mapped_transcript.append(current_block)
            
        # 6. Format Output
        if not mapped_transcript:
            await processing_msg.edit_text("❌ Transcription finished, but no speech was detected.")
            return

        output_lines = []
        for block in mapped_transcript:
            full_text = " ".join(block["text"])
            output_lines.append(f"👤 **{block['user']}:**\n{full_text}")
        
        final_text = "\n\n".join(output_lines)
        
        # Truncate if too long (Telelgram limit)
        if len(final_text) > 4000:
            final_text = final_text[:3950] + "\n\n... _(truncated)_"
            
        await processing_msg.edit_text(final_text, parse_mode="Markdown")
        
        # Log action
        action_logger.log_action(
            "batch_transcribe_concat",
            message.from_user,
            message.chat,
            f"Merged {len(valid_files_for_concat)} files, Duration: {current_time_offset:.1f}s"
        )
            
    except Exception as e:
        logger.exception(f"Batch transcription error: {e}")
        await processing_msg.edit_text("😕 An error occurred during batch processing.")
    
    finally:
        # Cleanup temp files
        for f in temp_files_to_cleanup:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except:
                    pass
