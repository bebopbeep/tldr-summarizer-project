# TLDR Summarizer Bot 🤖

A Telegram bot that automatically (or on-demand) transcribes voice messages, video notes, and videos using **Faster-Whisper-XXL**. It's designed to provide quick "TL;DR" summaries of audio/video content directly in your chats.

## ⚡ Features

-   **Automatic Transcription**: Automatically transcribes voice messages in chats (can be toggled in settings).
-   **Video Support**: Transcribes regular videos and round video notes.
-   **On-Demand Processing**: Reply to any media with `@mention` or `/textify` to trigger transcription.
-   **Local Bot API Support**: Configurable to work with a local Telegram Bot API server for higher file size limits.
-   **High Performance**: Uses `faster-whisper-xxl` for state-of-the-art accuracy and speed.
-   **User Settings**: Each user can configure their preferred language and transcription behavior.

## 🛠️ Setup

### Prerequisites

1.  **Python 3.10+**
2.  **FFmpeg**: Must be installed and available in your system PATH.
3.  **Faster-Whisper-XXL**: Download and extract the [Faster-Whisper-XXL executable](https://github.com/Purfview/whisper-standalone-win).

### Installation

1.  Clone the repository.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  **Configuration**:
    *   Copy `config.json.0` to `config.json`.
    *   Edit `config.json` and provide your `bot_token` and the path to your `whisper_exe_path`.

## 🚀 Running the Bot

```bash
python bot.py
```

## ⚙️ Configuration (`config.json`)

| Key | Description |
| :--- | :--- |
| `bot_token` | Your Telegram Bot Token from @BotFather |
| `api_base_url` | (Optional) URL for local Bot API server |
| `whisper_exe_path` | Absolute path to `faster-whisper-xxl.exe` |
| `ffmpeg_exe_path` | Path to FFmpeg (usually just `ffmpeg`) |
| `default_model` | Whisper model to use (e.g., `medium`, `large-v3`) |
| `temp_download_dir` | Directory for temporary audio processing |

## 📝 License

MIT
