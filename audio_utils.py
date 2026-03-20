"""
Audio utilities for media processing.
Wraps ffmpeg/ffprobe for duration extraction and concatenation.
"""

import subprocess
import logging
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import List

from config import FFMPEG_EXE_PATH, FFPROBE_EXE_PATH

logger = logging.getLogger(__name__)

def get_duration(file_path: str) -> float:
    """
    Get exact duration of an audio/video file using ffprobe.
    
    Args:
        file_path: Path to the media file
        
    Returns:
        Duration in seconds (float)
    """
    # Find ffprobe executable in PATH
    ffprobe_path = shutil.which(FFPROBE_EXE_PATH)
    if not ffprobe_path:
        path_env = os.environ.get("PATH", "Not set")
        logger.error(f"'{FFPROBE_EXE_PATH}' not found in system PATH. Please ensure ffprobe is installed and its location is in the PATH, or configure 'ffprobe_exe_path' in config.json.")
        logger.error(f"System PATH: {path_env}")
        raise FileNotFoundError(f"Could not find '{FFPROBE_EXE_PATH}' in PATH.")

    cmd = [
        ffprobe_path,
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        file_path
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        duration = float(data["format"]["duration"])
        return duration
    except Exception as e:
        logger.error(f"Error getting duration for {file_path}: {e}")
        raise RuntimeError(f"Could not determine duration of {file_path}") from e

def concatenate_files(file_paths: List[str], output_path: str, silence_duration: float = 1.0) -> None:
    """
    Concatenate multiple audio files with silence between them.
    """
    if not file_paths:
        raise ValueError("No files to concatenate")
        
    # Find ffmpeg executable in PATH
    ffmpeg_path = shutil.which(FFMPEG_EXE_PATH)
    if not ffmpeg_path:
        path_env = os.environ.get("PATH", "Not set")
        logger.error(f"'{FFMPEG_EXE_PATH}' not found in system PATH. Please ensure ffmpeg is installed and its location is in the PATH, or configure 'ffmpeg_exe_path' in config.json.")
        logger.error(f"System PATH: {path_env}")
        raise FileNotFoundError(f"Could not find '{FFMPEG_EXE_PATH}' in PATH.")

    temp_dir = Path(output_path).parent
    silence_file = temp_dir / "silence.mp3"
    
    if not silence_file.exists():
        subprocess.run([
            ffmpeg_path, "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono", 
            "-t", str(silence_duration), 
            "-q:a", "9", 
            str(silence_file)
        ], check=True, capture_output=True)

    cmd = [ffmpeg_path, "-y"]
    
    for f in file_paths:
        cmd.extend(["-i", f])
        
    cmd.extend(["-i", str(silence_file)])
    silence_idx = len(file_paths)
    
    filter_str = ""
    for i in range(len(file_paths)):
        filter_str += f"[{i}:a]"
        if i < len(file_paths) - 1:
            filter_str += f"[{silence_idx}:a]"
            
    total_segments = len(file_paths) + (len(file_paths) - 1)
    filter_str += f"concat=n={total_segments}:v=0:a=1[out]"
    
    cmd.extend(["-filter_complex", filter_str, "-map", "[out]", output_path])
    
    logger.info(f"Concatenating {len(file_paths)} files...")
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"FFmpeg concatenation failed: {e.stderr}")
        raise
