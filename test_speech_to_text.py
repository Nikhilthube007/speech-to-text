import contextlib
import io
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import speech_to_text as app


class SpeechTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "sample.WAV"
        self.target = self.root / "transcript.txt"
        with wave.open(str(self.source), "wb") as wav:
            wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\0" * 1600)

    def test_cli_requires_explicit_consent_even_when_paths_are_supplied(self):
        with patch.object(app, "transcribe_audio") as recognize, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(app.main([str(self.source), str(self.target)]), 2)
        recognize.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_interactive_decline_never_calls_the_provider(self):
        with patch("builtins.input", side_effect=[str(self.source), str(self.target), "", "no"]), \
                patch.object(app, "transcribe_audio") as recognize, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(app.main([]), 2)
        recognize.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_cli_reads_generated_wav_and_writes_utf8(self):
        original = self.source.read_bytes()
        with patch.object(app, "transcribe_audio", return_value="नमस्ते") as recognize, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(app.main([str(self.source), str(self.target), "--allow-upload", "--language", "hi-IN"]), 0)
        data, lang = recognize.call_args.args
        self.assertEqual(data.sample_rate, 8000)
        self.assertEqual(lang, "hi-IN")
        self.assertEqual(self.target.read_text(encoding="utf-8"), "नमस्ते")
        self.assertEqual(self.source.read_bytes(), original)

    def test_existing_output_is_not_modified_or_sent(self):
        self.target.write_text("keep me", encoding="utf-8")
        with patch.object(app, "transcribe_audio") as recognize, self.assertRaises(FileExistsError):
            app.speech_to_text(self.source, self.target, "en-US")
        recognize.assert_not_called()
        self.assertEqual(self.target.read_text(encoding="utf-8"), "keep me")

    def test_output_created_during_recognition_is_safe(self):
        def create_output(*args):
            self.target.write_text("created elsewhere", encoding="utf-8")
            return "new transcript"
        with patch.object(app, "transcribe_audio", side_effect=create_output), self.assertRaises(FileExistsError):
            app.speech_to_text(self.source, self.target, "en-US")
        self.assertEqual(self.target.read_text(encoding="utf-8"), "created elsewhere")

    def test_missing_ffmpeg_has_clear_error_and_no_output(self):
        audio = self.root / "audio.mp3"
        audio.touch()
        with patch.object(app.shutil, "which", return_value=None), self.assertRaisesRegex(ValueError, "FFmpeg"):
            app.speech_to_text(audio, self.target, "en-US")
        self.assertFalse(self.target.exists())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_real_conversion_is_isolated_and_cleaned_up(self):
        compressed = self.root / "sample.m4a"
        subprocess.run(["ffmpeg","-loglevel","error","-i",str(self.source),"-c:a","aac",str(compressed)],check=True)
        original = compressed.read_bytes()
        neighbor = compressed.with_suffix(".wav")
        if not neighbor.exists():
            neighbor.write_bytes(b"existing neighbor")
        untouched = neighbor.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "abort"):
            with app.prepare_voice_file(compressed) as wav:
                self.assertNotEqual(wav.parent, compressed.parent)
                with wave.open(str(wav), "rb") as f:
                    self.assertGreater(f.getnframes(), 0)
                raise RuntimeError("abort")
        self.assertFalse(wav.exists())
        self.assertEqual(neighbor.read_bytes(), untouched)
        self.assertEqual(compressed.read_bytes(), original)

    def test_provider_failure_creates_no_transcript(self):
        with patch.object(app, "transcribe_audio", side_effect=app.sr.RequestError("simulated")), \
                contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(app.main([str(self.source), str(self.target), "--allow-upload"]), 1)
        self.assertIn("Could not reach", error.getvalue())
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
