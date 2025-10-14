# Subtitle Generator

Automatically generate SRT subtitle files from video using OpenAI's Whisper API.

## Features

- Automatic language detection (supports multiple languages)
- Maximum 40 characters per line for optimal readability
- 3-second subtitle segments
- Batch processing for entire folders
- Extracts and compresses audio to stay within API limits
- Skips videos that already have subtitles

## Requirements

- Python 3.7+
- FFmpeg
- OpenAI API key

## Installation

1. Install dependencies:
```bash
pip install openai
```

2. Install FFmpeg (if not already installed):
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt-get install ffmpeg

# Windows
# Download from https://ffmpeg.org/download.html
```

3. Set your OpenAI API key as an environment variable:
```bash
export OPENAI_API_KEY='your-api-key-here'
```

## Usage

### Single Video File
```bash
python3 generate_srt.py video.mp4
```

### Custom Output Path
```bash
python3 generate_srt.py video.mp4 custom_output.srt
```

### Batch Process Entire Folder
```bash
python3 generate_srt.py /path/to/videos/
```

## Output

The script generates:
- `.srt` files in the same directory as the video files
- Subtitles split at natural word boundaries
- Maximum 40 characters per line
- ~3 seconds per subtitle segment

## Example Output

```
1
00:00:00,000 --> 00:00:03,000
Hello everyone! I just came back from

2
00:00:03,000 --> 00:00:06,000
Salzburg and wanted to share some
```

## Supported Video Formats

- `.mp4`
- `.mov`
- `.avi`
- `.mkv`
- `.m4v`
- `.flv`
- `.wmv`

## License

MIT
