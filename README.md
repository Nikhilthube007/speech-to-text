# Speech-to-Text

Turn a WAV, MP3, M4A, OGG, or FLAC recording into a UTF-8 text file. The script sends the audio to Google's speech recognition service only after you confirm. It does not replace the input, existing WAV files, or existing transcripts. Don't send sensitive recordings unless you're allowed to share them with Google.

## How to use it

1. Use Python 3.12 and run `python -m pip install -r requirements.txt` in this folder.
2. For MP3, M4A, OGG, or FLAC, install FFmpeg and make sure `ffmpeg -version` and `ffprobe -version` work in your terminal. Ordinary PCM WAV files skip this conversion.
3. Run `python speech_to_text.py` and follow the prompts. Choose a new filename, such as `transcript.txt`. Use the language code that matches the recording, such as `en-IN` or `hi-IN`.
4. Confirm that the audio can be sent to Google. A successful run prints the location of your new text file.

To run it without prompts:

```sh
python speech_to_text.py "recording.mp3" "transcript.txt" --language en-IN --allow-upload
```

You need internet access for recognition. For non-WAV inputs, the converted WAV is temporary and removed even if recognition fails. Google does the transcription; the script does not run a local speech model.

## Tests

Run `python -m unittest -v`. Tests use generated audio and a simulated Google response. No recordings are uploaded.
