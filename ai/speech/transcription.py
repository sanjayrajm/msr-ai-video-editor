"""Provider-neutral speech-to-text contracts; model adapters are optional plugins."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, Sequence
from ai.models import ModelInfo

@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float
    confidence: float | None = None
    def __post_init__(self):
        if not self.text.strip() or self.start < 0 or self.end <= self.start: raise ValueError("Invalid word timing")
        if self.confidence is not None and not 0 <= self.confidence <= 1: raise ValueError("Confidence must be between 0 and 1")

@dataclass(frozen=True)
class TranscriptSegment:
    text: str
    start: float
    end: float
    speaker_id: str | None = None
    words: tuple[Word, ...] = ()
    def __post_init__(self):
        if not self.text.strip() or self.start < 0 or self.end <= self.start: raise ValueError("Invalid transcript segment")
        if any(w.start < self.start or w.end > self.end for w in self.words): raise ValueError("Word timing is outside segment")

@dataclass(frozen=True)
class Transcription:
    asset_id: str
    language: str | None
    segments: tuple[TranscriptSegment, ...]
    model: ModelInfo
    def __post_init__(self):
        if not self.asset_id: raise ValueError("asset_id is required")
        if any(a.start > b.start for a, b in zip(self.segments, self.segments[1:])): raise ValueError("Segments must be ordered")

class SpeechProvider(Protocol):
    @property
    def model_info(self) -> ModelInfo: ...
    def transcribe(self, audio_path: str, language: str | None = None) -> Transcription: ...

FILLER_WORDS = {"um", "uh", "erm", "like", "you know", "எம்", "அம்"}
def find_filler_words(words: Sequence[Word], vocabulary: set[str] | None = None) -> list[Word]:
    fillers = {v.casefold() for v in (vocabulary or FILLER_WORDS)}
    return [w for w in words if w.text.strip(".,!?;:").casefold() in fillers]
