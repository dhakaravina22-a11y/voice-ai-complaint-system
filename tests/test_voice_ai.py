"""Module 2: Voice and AI drafting (scenarios S02, S03, S15-S27)."""
import json

import pytest

from app import ai as ai_module, speech as speech_module
from app.ai import GeminiAdapter
from app.models import AppError, Priority, ServiceUnavailable
from app.speech import DeepgramAdapter, read_audio_file
from conftest import FakeAI


class Reply:
    def __init__(self, status=200, data=None):
        self.status_code, self.ok, self._data = status, status < 400, data

    def json(self):
        return self._data


def deepgram(monkeypatch, reply):
    calls = []
    monkeypatch.setattr(speech_module.requests, "post", lambda *a, **k: calls.append(k) or reply)
    return calls


def heard(text):
    return Reply(data={"results": {"channels": [{"alternatives": [{"transcript": text}]}]}})


def test_s02_s03_deepgram_uses_mixed_language(monkeypatch):
    calls = deepgram(monkeypatch, heard("मेरा laptop"))
    assert DeepgramAdapter("key").transcribe(b"x", "audio/wav") == "मेरा laptop"
    assert calls[0]["params"]["model"] == "nova-3" and calls[0]["params"]["language"] == "multi"


def test_s15_silence(monkeypatch):
    deepgram(monkeypatch, heard(""))
    with pytest.raises(AppError, match="No speech"):
        DeepgramAdapter("key").transcribe(b"x", "audio/wav")


@pytest.mark.parametrize("reply", [Reply(401), Reply(500), Reply(200, {}), Reply(200, None)])
def test_s26_deepgram_down(monkeypatch, reply):
    deepgram(monkeypatch, reply)
    with pytest.raises(ServiceUnavailable):
        DeepgramAdapter("key").transcribe(b"x", "audio/wav")


def gemini(monkeypatch, *replies):
    left, calls = list(replies), []
    monkeypatch.setattr(ai_module.requests, "post", lambda *a, **k: calls.append(k) or left.pop(0))
    return calls


def answered(**changes):
    data = {"title": "T", "description": "D", "seat_number": "B-21", "category": "Network",
            "priority": "High", "it_related": True, "multiple_problems": False, **changes}
    return Reply(data={"candidates": [{"content": {"parts": [{"text": json.dumps(data)}]}}]})


def ask_gemini(text="words"):
    return GeminiAdapter("key", "model", pause=lambda s: None).draft(text, ["Laptop", "Network", "Other"])


def test_gemini_reply_becomes_a_draft(monkeypatch):
    gemini(monkeypatch, answered())
    d = ask_gemini()
    assert (d.seat, d.category, d.priority) == ("B-21", "Network", Priority.HIGH)


def test_gemini_cannot_leave_the_allowed_lists(monkeypatch):
    gemini(monkeypatch, answered(category="Payroll", priority="Urgent"))
    d = ask_gemini()
    assert (d.category, d.priority) == ("Other", Priority.MEDIUM)


@pytest.mark.parametrize("replies", [[Reply(400)], [Reply(429), Reply(429)], [Reply(200, {})],
                                     [Reply(data={"candidates": [{"content": {"parts": [{"text": "[]"}]}}]})]])
def test_s27_gemini_down(monkeypatch, replies):
    gemini(monkeypatch, *replies)
    with pytest.raises(ServiceUnavailable):
        ask_gemini()


def test_gemini_retries_when_busy(monkeypatch):
    gemini(monkeypatch, Reply(503), answered())
    assert ask_gemini().title == "T"


def test_s22_two_problems(w):
    w.ai.result = {**FakeAI.result, "multiple_problems": True}
    assert "more than one problem" in w.type(w.employee, "words", screen="_type")


def test_s23_not_it(w):
    w.ai.result = {**FakeAI.result, "it_related": False}
    assert "IT complaints only" in w.type(w.employee, "my salary is late", screen="_type")


def test_audio_file(tmp_path):
    good = tmp_path / "a.wav"
    good.write_bytes(b"x")
    assert read_audio_file(f'"{good}"') == (b"x", read_audio_file(str(good))[1])
    with pytest.raises(AppError):
        read_audio_file(str(tmp_path / "missing.wav"))
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(AppError):
        read_audio_file(str(tmp_path / "notes.txt"))
