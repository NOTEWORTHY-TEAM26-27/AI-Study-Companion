import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from noteworthy_app.transcription import (
    get_or_create_transcript,
)


class TestTranscription(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.audio = b"sample audio recording"

        self.sample_transcript = {
            "duration": 10.0,
            "text": "This is a test lecture.",
            "segments": [
                {
                    "start": 0.0,
                    "end": 10.0,
                    "text": "This is a test lecture.",
                }
            ],
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch("noteworthy_app.transcription.transcribe_recording")
    def test_transcript_is_saved(self, mock_transcribe):
        mock_transcribe.return_value = self.sample_transcript.copy()

        result = get_or_create_transcript(
            self.data_dir, self.audio
        )

        path = (
            self.data_dir
            / "transcripts"
            / f"{result['recording_id']}.json"
        )

        self.assertTrue(path.exists())
        saved = json.loads(path.read_text())
        self.assertEqual(saved, result)
        mock_transcribe.assert_called_once_with(self.audio)

    @patch("noteworthy_app.transcription.transcribe_recording")
    def test_duplicate_recording_uses_cache(self, mock_transcribe):
        mock_transcribe.return_value = self.sample_transcript.copy()

        first = get_or_create_transcript(
            self.data_dir, self.audio
        )

        second = get_or_create_transcript(
            self.data_dir, self.audio
        )

        self.assertEqual(first, second)
        mock_transcribe.assert_called_once()

    @patch("noteworthy_app.transcription.transcribe_recording")
    def test_different_recordings(self, mock_transcribe):
        mock_transcribe.side_effect = (
            lambda audio: self.sample_transcript.copy()
        )

        first = get_or_create_transcript(
            self.data_dir, b"recording one"
        )

        second = get_or_create_transcript(
            self.data_dir, b"recording two"
        )

        self.assertNotEqual(
            first["recording_id"],
            second["recording_id"],
        )

        self.assertEqual(mock_transcribe.call_count, 2)

    @patch("noteworthy_app.transcription.transcribe_recording")
    def test_timestamps_are_preserved(self, mock_transcribe):
        mock_transcribe.return_value = self.sample_transcript.copy()

        result = get_or_create_transcript(
            self.data_dir, self.audio
        )

        self.assertEqual(
            result["segments"],
            self.sample_transcript["segments"],
        )

    @patch("noteworthy_app.transcription.transcribe_recording")
    def test_empty_recording(self, mock_transcribe):
        with self.assertRaises(ValueError):
            get_or_create_transcript(
                self.data_dir, b""
            )

        mock_transcribe.assert_not_called()

    @patch("noteworthy_app.transcription.transcribe_recording")
    def test_owner_isolation(self, mock_transcribe):
        mock_transcribe.side_effect = (
            lambda audio: self.sample_transcript.copy()
        )

        first = get_or_create_transcript(
            self.data_dir, self.audio, owner="student1"
        )

        second = get_or_create_transcript(
            self.data_dir, self.audio, owner="student2"
        )

        self.assertNotEqual(
            first["recording_id"],
            second["recording_id"],
        )

        self.assertEqual(mock_transcribe.call_count, 2)


if __name__ == "__main__":
    unittest.main()
