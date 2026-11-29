import hashlib
import json
import os
import tempfile
import threading
import urllib.request
from pathlib import Path

_cache_lock = threading.Lock()


def transcribe_recording(audio_bytes: bytes) -> dict:
    url = os.getenv(
        "TRANSCRIPTION_URL",
        "http://127.0.0.1:8001/transcribe",
    )

    request = urllib.request.Request(
        url,
        data=audio_bytes,
        headers={"Content-Type": "application/octet-stream"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=18000) as response:
        return json.loads(response.read().decode("utf-8"))


def get_or_create_transcript(
    data_dir: Path,
    audio_bytes: bytes,
    owner: str | None = None,
) -> dict:

    if not audio_bytes:
        raise ValueError("Audio recording is empty")

    cache_dir = Path(data_dir) / "transcripts"
    cache_dir.mkdir(parents=True, exist_ok=True)

    hash_input = audio_bytes

    if owner is not None:
        hash_input = owner.encode("utf-8") + b":" + audio_bytes

    recording_id = hashlib.sha256(hash_input).hexdigest()
    transcript_path = cache_dir / f"{recording_id}.json"

    # A finished transcript is written with an atomic replace, so it can be read without the
    # lock; the lock only stops two requests from transcribing the same recording at once.
    if transcript_path.exists():
        return json.loads(transcript_path.read_text(encoding="utf-8"))

    with _cache_lock:
        if transcript_path.exists():
            return json.loads(transcript_path.read_text(encoding="utf-8"))

        transcript = transcribe_recording(audio_bytes)
        transcript["recording_id"] = recording_id

        temporary = tempfile.NamedTemporaryFile(
            dir=cache_dir,
            prefix=".transcript-",
            delete=False,
        )

        try:
            with temporary:
                temporary.write(json.dumps(transcript).encode("utf-8"))

            Path(temporary.name).replace(transcript_path)

        finally:
            Path(temporary.name).unlink(missing_ok=True)

        return transcript
