"""Check the transcription service's chunk timestamps and length limit without Whisper installed."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

SERVER = Path(__file__).parents[1] / "transcription_service" / "server.py"


def load_server():
    whisper = types.ModuleType("faster_whisper")
    whisper.WhisperModel = object
    audio = types.ModuleType("faster_whisper.audio")
    audio.decode_audio = lambda *args, **kwargs: []
    stubs = {"faster_whisper": whisper, "faster_whisper.audio": audio}
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("transcription_server", SERVER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


class FakeSegment:
    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text


class FakeModel:
    """Returns one segment per chunk that runs 5 seconds past the chunk's end."""

    def transcribe(self, chunk, **kwargs):
        return [FakeSegment(0.0, len(chunk) / 10 + 5, " words ")], None


class TranscriptionServiceTests(unittest.TestCase):
    def setUp(self):
        self.server = load_server()
        # 10 samples a second keeps the fake recording small.
        self.enterContext(mock.patch.object(self.server, "SAMPLE_RATE", 10))
        self.enterContext(mock.patch.object(self.server, "get_model", return_value=FakeModel()))
        self.enterContext(mock.patch.object(self.server, "recording_seconds", return_value=None))

    def test_segments_end_inside_their_own_chunk(self):
        recording = [0.0] * (607 * 10)
        with mock.patch.object(self.server, "decode_audio", return_value=recording):
            result = self.server.transcribe_audio(b"audio")

        self.assertEqual(result["duration"], 607.0)
        spans = [(segment["start"], segment["end"]) for segment in result["segments"]]
        self.assertEqual(spans, [(0.0, 300.0), (300.0, 600.0), (600.0, 607.0)])

    def test_recordings_over_the_limit_are_refused_before_decoding(self):
        decode = mock.Mock()
        too_long = self.server.MAX_AUDIO_SECONDS + 1
        with (
            mock.patch.object(self.server, "recording_seconds", return_value=too_long),
            mock.patch.object(self.server, "decode_audio", decode),
        ):
            with self.assertRaises(self.server.RecordingTooLong):
                self.server.transcribe_audio(b"audio")
        decode.assert_not_called()

    def test_recordings_without_a_length_in_the_header_are_still_transcribed(self):
        recording = [0.0] * (12 * 10)
        with mock.patch.object(self.server, "decode_audio", return_value=recording):
            result = self.server.transcribe_audio(b"audio")
        self.assertEqual(result["duration"], 12.0)


if __name__ == "__main__":
    unittest.main()
