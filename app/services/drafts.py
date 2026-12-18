"""Voice to text to complaint draft."""
from __future__ import annotations

from ..ai import AIService
from ..models import Draft
from ..repositories import CategoryRepository
from ..speech import SpeechToTextService


class DraftService:
    """Voice to text to draft."""

    def __init__(self, speech: SpeechToTextService, ai: AIService, categories: CategoryRepository):
        self._speech = speech
        self._ai = ai
        self._categories = categories

    def transcribe(self, audio: bytes, content_type: str) -> str:
        return self._speech.transcribe(audio, content_type)

    def draft(self, text: str) -> Draft:
        return self._ai.draft(text, self.category_names())

    def category_names(self) -> list[str]:
        return [c.name for c in self._categories.all(active_only=True)]
