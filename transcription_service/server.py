import io
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHUNK_SECONDS = 300
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
# The whole recording is decoded into memory before chunking (about 6 bytes per sample), so the
# limit is on length, not only on file size: 3 hours is about 1 GB while decoding.
MAX_AUDIO_SECONDS = 3 * 60 * 60

model = None
transcription_lock = threading.Lock()


def get_model():
    global model

    if model is None:
        logger.info("Loading Whisper small model")
        model = WhisperModel(
            "small",
            device="cpu",
            compute_type="int8",
            cpu_threads=2,
        )

    return model


class RecordingTooLong(ValueError):
    pass


def recording_seconds(audio_bytes):
    """Length from the file's header, or None when the header has none (browser WebM)."""
    import av

    try:
        with av.open(io.BytesIO(audio_bytes), metadata_errors="ignore") as container:
            if container.duration is not None:
                return container.duration / av.time_base
    except av.error.FFmpegError:
        return None
    return None


def transcribe_audio(audio_bytes):
    seconds = recording_seconds(audio_bytes)
    if seconds is not None and seconds > MAX_AUDIO_SECONDS:
        raise RecordingTooLong(f"Recording is longer than {MAX_AUDIO_SECONDS // 3600} hours")

    audio = decode_audio(
        io.BytesIO(audio_bytes),
        sampling_rate=SAMPLE_RATE,
    )

    if len(audio) == 0:
        raise ValueError("Audio recording is empty")

    chunk_size = CHUNK_SECONDS * SAMPLE_RATE
    duration = len(audio) / SAMPLE_RATE
    transcript_segments = []

    whisper = get_model()

    for start in range(0, len(audio), chunk_size):
        chunk = audio[start : start + chunk_size]
        offset = start / SAMPLE_RATE
        chunk_seconds = len(chunk) / SAMPLE_RATE

        logger.info(
            "Transcribing chunk starting at %.2f seconds",
            offset,
        )

        segments, _ = whisper.transcribe(
            chunk,
            beam_size=5,
            vad_filter=True,
        )

        for segment in segments:
            transcript_segments.append(
                {
                    "start": round(segment.start + offset, 3),
                    # Keep each segment inside its own chunk so chunks never overlap.
                    "end": round(min(segment.end, chunk_seconds) + offset, 3),
                    "text": segment.text.strip(),
                }
            )

    return {
        "duration": round(duration, 3),
        "text": " ".join(segment["text"] for segment in transcript_segments),
        "segments": transcript_segments,
    }


class TranscriptionHandler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        response = json.dumps(data).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/transcribe":
            self.send_json(404, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid content length"})
            return

        if length <= 0:
            self.send_json(400, {"error": "No audio provided"})
            return

        if length > MAX_UPLOAD_BYTES:
            self.send_json(413, {"error": "Audio file too large"})
            return

        try:
            audio_bytes = self.rfile.read(length)

            if len(audio_bytes) != length:
                self.send_json(400, {"error": "Incomplete upload"})
                return

            with transcription_lock:
                result = transcribe_audio(audio_bytes)

            self.send_json(200, result)

        except RecordingTooLong as error:
            self.send_json(413, {"error": str(error)})

        except Exception:
            logger.exception("Transcription failed")
            self.send_json(
                500,
                {"error": "Transcription failed"},
            )


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        ("0.0.0.0", 8001),
        TranscriptionHandler,
    )

    logger.info("Transcription service running on port 8001")
    server.serve_forever()
