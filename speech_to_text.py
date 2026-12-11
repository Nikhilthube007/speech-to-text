"""Transcribe an audio file using Google's hosted speech recognizer."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import speech_recognition as sr
from pydub import AudioSegment
from pydub.exceptions import CouldntDecodeError, CouldntEncodeError

SUPPORTED = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}


@contextmanager
def prepare_voice_file(path):
    """Yield the original WAV or an isolated WAV conversion, then clean up."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Unsupported audio format: {suffix or '(no extension)'}")
    if suffix == ".wav":
        yield path
        return
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise ValueError("Install FFmpeg (including ffprobe) and add it to PATH for non-WAV files.")
    with TemporaryDirectory(prefix="speech-to-text-") as folder:
        wav = Path(folder) / "input.wav"
        with AudioSegment.from_file(str(path)).export(str(wav), format="wav"):
            pass
        yield wav


def transcribe_audio(audio_data, language):
    """Send audio to Google and return the text it recognized."""
    return sr.Recognizer().recognize_google(audio_data, language=language)


def write_transcription_to_file(text, output_file):
    # Exclusive creation also protects a file created during recognition.
    with Path(output_file).open("x", encoding="utf-8") as stream:
        stream.write(text)


def speech_to_text(input_path, output_path, language):
    """Send the given audio to Google, then save a new UTF-8 transcript."""
    source, target = Path(input_path), Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(f"Audio file not found: {source}")
    if not target.parent.is_dir():
        raise FileNotFoundError(f"Output folder not found: {target.parent}")
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Output already exists: {target}. Choose a new filename.")
    if not language.strip():
        raise ValueError("Provide a language code, such as en-US.")
    with prepare_voice_file(source) as wav:
        with sr.AudioFile(str(wav)) as audio:
            data = sr.Recognizer().record(audio)
        text = transcribe_audio(data, language.strip())
        write_transcription_to_file(text, target)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", help="Audio file (WAV, MP3, M4A, OGG, or FLAC)")
    parser.add_argument("output", nargs="?", help="New text file")
    parser.add_argument("--language", default="en-US")
    parser.add_argument("--allow-upload", action="store_true", help="Allow sending audio to Google")
    args = parser.parse_args(argv)
    try:
        if args.input is None and args.output is None:
            source = input("Audio file: ").strip()
            output = input("New transcript file: ").strip()
            language = input(f"Language code [{args.language}]: ").strip() or args.language
            upload = args.allow_upload or input("Send this audio to Google? [y/N]: ").strip().lower() in {"y", "yes"}
        else:
            if args.input is None or args.output is None:
                parser.error("Provide both the audio and transcript paths.")
            source, output, language, upload = args.input, args.output, args.language, args.allow_upload
        if not upload:
            print("No audio sent. Confirm in the prompt or use --allow-upload.", file=sys.stderr)
            return 2
        if not source or not output:
            raise ValueError("Both file paths are required.")
        speech_to_text(source, output, language)
    except sr.UnknownValueError:
        print("Error: Google could not recognize speech in that audio.", file=sys.stderr)
        return 1
    except sr.RequestError:
        print("Error: Could not reach Google's speech service. Check your connection and try again.", file=sys.stderr)
        return 1
    except (CouldntDecodeError, CouldntEncodeError):
        print("Error: FFmpeg could not convert that audio.", file=sys.stderr)
        return 1
    except (OSError, ValueError, EOFError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Saved transcript to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
