"""
Faster-Whisper-XXL transcriber wrapper.
Calls the faster-whisper-xxl.exe CLI tool and parses output.
"""

import subprocess
import os
import re
from pathlib import Path
from typing import Optional
import tempfile

from config import WHISPER_EXE_PATH, DEFAULT_MODEL, DEFAULT_LANGUAGE, TEMP_DOWNLOAD_DIR


def transcribe(
    file_path: str,
    language: Optional[str] = None,
    model: Optional[str] = None,
    timeout: int = 600
) -> str:
    """
    Transcribe an audio or video file using faster-whisper-xxl.exe.
    
    Args:
        file_path: Path to the audio/video file
        language: Language code (e.g., 'en', 'ru') or None for auto-detect
        model: Whisper model to use (e.g., 'large-v3', 'turbo')
        timeout: Timeout in seconds for the transcription process.
    
    Returns:
        Transcribed text as a string
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    if not os.path.exists(WHISPER_EXE_PATH):
        raise FileNotFoundError(f"Whisper executable not found: {WHISPER_EXE_PATH}")
    
    # Use defaults if not specified
    model = model or DEFAULT_MODEL
    language = language or DEFAULT_LANGUAGE
    
    # Build command
    cmd = [
        WHISPER_EXE_PATH,
        file_path,
        "--model", model,
        "--output_dir", TEMP_DOWNLOAD_DIR,
        "--output_format", "txt",  # Plain text output
    ]
    
    # Add language if specified (otherwise auto-detect)
    if language:
        cmd.extend(["--language", language])
    
    try:
        # Run the transcription
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout
        )
        
        # Find and read the output file
        input_basename = Path(file_path).stem
        output_file = Path(TEMP_DOWNLOAD_DIR) / f"{input_basename}.txt"
        
        text = ""
        if output_file.exists():
            with open(output_file, "r", encoding="utf-8") as f:
                text = f.read().strip()
            
            # Clean up output file
            try:
                output_file.unlink()
            except Exception:
                pass
        
        elif result.returncode == 0:
            text = result.stdout
        else:
            error_msg = result.stderr or result.stdout or "Unknown error"
            raise RuntimeError(f"Transcription failed: {error_msg}")

        return _strip_timestamps(text)
            
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Transcription timed out after {timeout} seconds")


def transcribe_with_segments(
    file_path: str,
    language: Optional[str] = None,
    model: Optional[str] = None,
    timeout: int = 600
) -> list:
    """
    Transcribe and return list of segments with timestamps.
    Returns: [{"start": 0.0, "end": 1.0, "text": "foo"}]
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    if not os.path.exists(WHISPER_EXE_PATH):
        raise FileNotFoundError(f"Whisper executable not found: {WHISPER_EXE_PATH}")
    
    model = model or DEFAULT_MODEL
    language = language or DEFAULT_LANGUAGE
    
    cmd = [
        WHISPER_EXE_PATH,
        file_path,
        "--model", model,
        "--output_dir", TEMP_DOWNLOAD_DIR,
        "--output_format", "txt", 
    ]
    
    if language:
        cmd.extend(["--language", language])
        
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout
        )
        
        input_basename = Path(file_path).stem
        output_file = Path(TEMP_DOWNLOAD_DIR) / f"{input_basename}.txt"
        
        raw_text = ""
        if output_file.exists():
            with open(output_file, "r", encoding="utf-8") as f:
                raw_text = f.read().strip()
            try:
                output_file.unlink()
            except:
                pass
        elif result.returncode == 0:
            raw_text = result.stdout
        else:
            raise RuntimeError(f"Transcription failed: {result.stderr}")
            
        return _parse_timestamps(raw_text)
        
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Transcription timed out after {timeout} seconds")


def _parse_timestamps(text: str) -> list:
    """
    Parse text with [start --> end] timestamps into segments.
    """
    segments = []
    
    # Regex for: [00:00.000 --> 00:05.000] Text
    # Or: [00:00:00.000 --> 00:00:05.000] Text
    pattern = re.compile(r"\[(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3})\s*-->\s*(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3})\]\s*(.*)")
    
    def parse_time(t_str):
        # Convert 00:00.000 or 00:00:00.000 to seconds
        t_str = t_str.replace(',', '.')
        parts = t_str.split(':')
        if len(parts) == 3:
            h, m, s = parts
            return int(h) * 3600 + int(m) * 60 + float(s)
        else:
            m, s = parts
            return int(m) * 60 + float(s)

    for line in text.splitlines():
        line = line.strip()
        if not line: 
            continue
            
        match = pattern.match(line)
        if match:
            start_str, end_str, content = match.groups()
            try:
                start = parse_time(start_str)
                end = parse_time(end_str)
                segments.append({
                    "start": start,
                    "end": end,
                    "text": content.strip()
                })
            except Exception:
                continue
                
    return segments


def _strip_timestamps(text: str) -> str:
    """
    Remove timestamps from transcription and return clean continuous text.
    Handles formats like:
    - [00:00.000 --> 00:05.000] text
    - [00:00:00.000 --> 00:00:05.000] text
    - 00:00.000 - 00:05.000 text
    """
    if not text:
        return ""
    
    lines = []
    for line in text.split("\n"):
        line = line.strip()
        
        # Skip empty lines
        if not line:
            continue
        
        # Skip log messages
        if line.startswith("Detected") or line.startswith("Starting") or line.startswith("Transcription"):
            continue
        if line.startswith("Operation finished") or line.startswith("Subtitles are written"):
            continue
        
        # Remove timestamp patterns from the line
        # Pattern: [00:00.000 --> 00:05.000]
        line = re.sub(r"^\[\d{1,2}:\d{2}[:.]\d{3}\s*-->\s*\d{1,2}:\d{2}[:.]\d{3}\]\s*", "", line)
        # Pattern: [00:00:00.000 --> 00:00:05.000]
        line = re.sub(r"^\[\d{1,2}:\d{2}:\d{2}[:.]\d{3}\s*-->\s*\d{1,2}:\d{2}:\d{2}[:.]\d{3}\]\s*", "", line)
        # Pattern: 00:00.000 - 00:05.000
        line = re.sub(r"^\d{1,2}:\d{2}[:.]\d{3}\s*-\s*\d{1,2}:\d{2}[:.]\d{3}\s*", "", line)
        
        # Skip if line is now empty after removing timestamps
        if not line.strip():
            continue
            
        # Skip lines that are just timestamps or brackets
        if re.match(r"^[\[\]\d:.\-\s>]+$", line):
            continue
        
        lines.append(line.strip())
    
    # Join all lines into continuous text
    return " ".join(lines)


def format_transcription(text: str, author_name: Optional[str] = None, max_length: int = 4000) -> str:
    """
    Format transcription for Telegram message.
    Telegram has a 4096 character limit per message.
    
    Args:
        text: Raw transcription text
        author_name: Name of the message author (optional)
        max_length: Maximum message length
    
    Returns:
        Formatted text, possibly truncated with indicator
    """
    if not text:
        return "❌ No speech detected in the audio."
    
    text = text.strip()
    
    # Build header with author if provided
    if author_name:
        header = f"📝 **{author_name}:**\n\n"
    else:
        header = "📝 **Transcription:**\n\n"
    
    # Account for header length in max_length
    available_length = max_length - len(header) - 50
    
    if len(text) <= available_length:
        return f"{header}{text}"
    
    # Truncate with ellipsis
    truncated = text[:available_length]
    # Try to break at a sentence or word boundary
    last_period = truncated.rfind(".")
    last_space = truncated.rfind(" ")
    
    if last_period > available_length - 200:
        truncated = truncated[:last_period + 1]
    elif last_space > available_length - 100:
        truncated = truncated[:last_space]
    
    return f"{header}{truncated}\n\n... _(truncated, message too long)_"
