#!/usr/bin/env python3
"""
Script to generate SRT subtitle files from video using OpenAI Whisper API.
Automatically detects the native language and limits lines to 50 characters.
"""

import os
import sys
import subprocess
import tempfile
from openai import OpenAI
from pathlib import Path
import textwrap


def split_subtitle_text(text, max_chars=40):
    """
    Split subtitle text into multiple lines with max_chars per line.
    Tries to split at natural word boundaries.
    """
    if len(text) <= max_chars:
        return text

    # Use textwrap to split at word boundaries
    lines = textwrap.wrap(text, width=max_chars, break_long_words=False, break_on_hyphens=False)
    return '\n'.join(lines)


def format_timestamp(seconds):
    """Convert seconds to SRT timestamp format (HH:MM:SS,mmm)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def extract_audio(video_path, output_audio_path):
    """Extract audio from video using ffmpeg"""
    print("Extracting audio from video...")
    cmd = [
        'ffmpeg', '-i', str(video_path),
        '-vn',  # No video
        '-acodec', 'libmp3lame',  # MP3 codec
        '-ab', '64k',  # Lower bitrate to reduce file size
        '-ar', '16000',  # 16kHz sample rate (good enough for speech)
        '-ac', '1',  # Mono audio
        '-y',  # Overwrite output file
        str(output_audio_path)
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {result.stderr}")

    print(f"Audio extracted to: {output_audio_path}")


def generate_srt(video_path, api_key, output_path=None):
    """
    Generate SRT file from video using OpenAI Whisper API.

    Args:
        video_path: Path to the video file
        api_key: OpenAI API key
        output_path: Optional output path for SRT file (defaults to video name + .srt)

    Returns:
        Path to the generated SRT file
    """
    # Initialize OpenAI client
    client = OpenAI(api_key=api_key)

    # Validate input file
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    # Set output path
    if output_path is None:
        output_path = video_path.with_suffix('.srt')
    else:
        output_path = Path(output_path)

    print(f"Processing video: {video_path}")

    # Create temporary audio file
    temp_audio = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
    temp_audio_path = temp_audio.name
    temp_audio.close()

    try:
        # Extract audio from video
        extract_audio(video_path, temp_audio_path)

        print("Transcribing with Whisper API (this may take a few minutes)...")

        # Open and send audio file to Whisper API
        with open(temp_audio_path, 'rb') as audio_file:
            # Request verbose JSON format to get word-level timestamps
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                response_format="verbose_json",
                timestamp_granularities=["segment"]
            )
    finally:
        # Clean up temporary audio file
        if os.path.exists(temp_audio_path):
            os.unlink(temp_audio_path)

    # Get detected language
    language = transcript.language
    print(f"Detected language: {language}")

    # Generate SRT content with max 40 chars per 3 seconds
    srt_content = []
    subtitle_index = 1

    for segment in transcript.segments:
        segment_text = segment.text.strip()
        segment_duration = segment.end - segment.start

        # Split into 3-second chunks
        max_duration = 3.0
        current_time = segment.start

        # Split text into words
        words = segment_text.split()
        current_chunk = []
        current_chunk_chars = 0

        for word in words:
            word_with_space = word + " "
            # If adding this word exceeds 40 chars, create a new subtitle
            if current_chunk and (current_chunk_chars + len(word_with_space) > 40):
                # Create subtitle entry
                chunk_text = ' '.join(current_chunk)
                chunk_end_time = min(current_time + max_duration, segment.end)

                srt_content.append(f"{subtitle_index}")
                srt_content.append(f"{format_timestamp(current_time)} --> {format_timestamp(chunk_end_time)}")
                srt_content.append(split_subtitle_text(chunk_text, max_chars=40))
                srt_content.append("")

                subtitle_index += 1
                current_time = chunk_end_time
                current_chunk = [word]
                current_chunk_chars = len(word_with_space)
            else:
                current_chunk.append(word)
                current_chunk_chars += len(word_with_space)

        # Add remaining text
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            chunk_end_time = segment.end

            srt_content.append(f"{subtitle_index}")
            srt_content.append(f"{format_timestamp(current_time)} --> {format_timestamp(chunk_end_time)}")
            srt_content.append(split_subtitle_text(chunk_text, max_chars=40))
            srt_content.append("")

            subtitle_index += 1

    # Write SRT file
    srt_text = '\n'.join(srt_content)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(srt_text)

    print(f"✓ SRT file generated: {output_path}")
    print(f"  Total subtitle entries: {subtitle_index - 1}")

    return output_path


def process_folder(folder_path, api_key):
    """Process all video files in a folder"""
    folder_path = Path(folder_path)
    if not folder_path.exists():
        raise FileNotFoundError(f"Folder not found: {folder_path}")

    # Supported video extensions
    video_extensions = ['.mp4', '.mov', '.avi', '.mkv', '.m4v', '.flv', '.wmv']

    # Find all video files
    video_files = []
    for ext in video_extensions:
        video_files.extend(folder_path.glob(f'*{ext}'))
        video_files.extend(folder_path.glob(f'*{ext.upper()}'))

    if not video_files:
        print(f"No video files found in {folder_path}")
        return

    print(f"Found {len(video_files)} video file(s) to process\n")

    successful = 0
    failed = 0

    for i, video_file in enumerate(video_files, 1):
        # Check if SRT already exists
        srt_file = video_file.with_suffix('.srt')
        if srt_file.exists():
            print(f"[{i}/{len(video_files)}] Skipping {video_file.name} (SRT already exists)")
            continue

        print(f"\n{'='*60}")
        print(f"[{i}/{len(video_files)}] Processing: {video_file.name}")
        print(f"{'='*60}")

        try:
            generate_srt(video_file, api_key)
            successful += 1
        except Exception as e:
            print(f"✗ Failed: {e}", file=sys.stderr)
            failed += 1
            continue

    print(f"\n{'='*60}")
    print(f"Batch processing complete!")
    print(f"  Successful: {successful}")
    print(f"  Failed: {failed}")
    print(f"  Skipped: {len(video_files) - successful - failed}")
    print(f"{'='*60}")


def main():
    """Main entry point for command-line usage"""
    if len(sys.argv) < 2:
        print("Usage: python generate_srt.py <video_file_or_folder> [output_file]")
        print("\nExamples:")
        print("  Single file: python generate_srt.py video.mp4")
        print("  Single file: python generate_srt.py video.mp4 custom_output.srt")
        print("  Batch folder: python generate_srt.py /path/to/videos/")
        sys.exit(1)

    input_path = sys.argv[1]

    # API key from environment variable
    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable is not set", file=sys.stderr)
        print("Please set it with: export OPENAI_API_KEY='your-api-key'", file=sys.stderr)
        sys.exit(1)

    try:
        # Check if input is a directory
        if os.path.isdir(input_path):
            process_folder(input_path, api_key)
        else:
            # Single file processing
            output_path = sys.argv[2] if len(sys.argv) > 2 else None
            generate_srt(input_path, api_key, output_path)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
