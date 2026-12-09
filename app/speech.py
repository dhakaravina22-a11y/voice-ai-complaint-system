"""Recording from the microphone, and turning speech into text."""
from __future__ import annotations

import io
import mimetypes
import wave
from abc import ABC, abstractmethod
from pathlib import Path

import requests

from .models import AppError, ServiceUnavailable

RATE = 16000
MAX_SECONDS = 120
MAX_FILE_MB = 25


class SpeechToTextService(ABC):
    @abstractmethod
    def transcribe(self, audio: bytes, content_type: str) -> str:
        """Return what was said. Raises AppError if nothing was heard."""


class DeepgramAdapter(SpeechToTextService):
    URL = "https://api.deepgram.com/v1/listen"
    # "multi" understands English, Hindi and a mix of both in one recording.
    PARAMS = {"model": "nova-3", "language": "multi", "smart_format": "true"}

    def __init__(self, api_key: str):
        self._key = api_key

    def transcribe(self, audio: bytes, content_type: str) -> str:
        if not self._key:
            raise ServiceUnavailable("DEEPGRAM_API_KEY is missing from the .env file.")
        try:
            response = requests.post(
                self.URL, params=self.PARAMS, data=audio, timeout=60,
                headers={"Authorization": f"Token {self._key}", "Content-Type": content_type})
        except requests.RequestException:
            raise ServiceUnavailable("Could not reach Deepgram. Check your internet connection.")
        if response.status_code in (401, 403):
            raise ServiceUnavailable("Deepgram did not accept the API key in the .env file.")
        if response.status_code == 400:
            raise AppError("Deepgram could not read that audio. Please try again.")
        if not response.ok:
            raise ServiceUnavailable(f"Deepgram is unavailable (error {response.status_code}).")
        try:
            text = response.json()["results"]["channels"][0]["alternatives"][0]["transcript"].strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ServiceUnavailable("Deepgram sent a reply that could not be understood.")
        if not text:
            raise AppError("No speech was heard. Please try again.")
        return text


class Recorder:
    """Records into memory only, so no recording is ever left on disk."""

    def record(self, wait_for_stop) -> bytes:
        """Record until wait_for_stop() returns, and return WAV audio."""
        try:
            import sounddevice
        except (ImportError, OSError):
            raise ServiceUnavailable("The microphone library is not installed.")

        chunks: list[bytes] = []
        size = 0

        def collect(data, _frames, _time, _status):
            nonlocal size
            if size < RATE * 2 * MAX_SECONDS:
                chunks.append(bytes(data))
                size += len(chunks[-1])

        try:
            with sounddevice.RawInputStream(samplerate=RATE, channels=1, dtype="int16",
                                            callback=collect):
                wait_for_stop()
        except sounddevice.PortAudioError:
            raise ServiceUnavailable("No working microphone was found. Check that it is connected "
                                     "and that Windows allows apps to use it.")
        return to_wav(b"".join(chunks))


def to_wav(samples: bytes) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(samples)
    return buffer.getvalue()


def read_audio_file(path: str) -> tuple[bytes, str]:
    file = Path(path.strip().strip('"'))
    if not file.is_file():
        raise AppError("That file was not found.")
    content_type = mimetypes.guess_type(file.name)[0] or ""
    if not content_type.startswith(("audio/", "video/")):
        raise AppError("Please choose an audio file, such as .wav, .mp3 or .m4a.")
    if file.stat().st_size > MAX_FILE_MB * 1024 * 1024:
        raise AppError(f"That file is larger than {MAX_FILE_MB} MB.")
    try:
        return file.read_bytes(), content_type
    except OSError:
        raise AppError("That file could not be opened.")
