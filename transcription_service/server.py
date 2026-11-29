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


def transcribe_audio(audio_bytes):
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
        chunk = audio[start:start + chunk_size]
        offset = start / SAMPLE_RATE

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
            transcript_segments.append({
                "start": round(segment.start + offset, 3),
                "end": round(
                    min(segment.end + offset, duration), 3
                ),
                "text": segment.text.strip(),
            })

    return {
        "duration": round(duration, 3),
        "text": " ".join(
            segment["text"]
            for segment in transcript_segments
        ),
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
            length = int(
                self.headers.get("Content-Length", "0")
            )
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
