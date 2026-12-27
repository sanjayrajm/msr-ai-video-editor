"""Optional faster-whisper adapter; refuses remote model downloads by default."""
from __future__ import annotations
from pathlib import Path
from ai.models import ModelInfo
from ai.speech.transcription import SpeechProvider, Transcription, TranscriptSegment, Word

class WhisperProvider(SpeechProvider):
    def __init__(self, model_path: str | Path, model_name: str = "Whisper local", version: str = "unknown", license_name: str = "See model card", device: str = "cpu", compute_type: str = "int8", allow_download: bool = False):
        self.model_path = str(model_path)
        self.device, self.compute_type = device, compute_type
        self.allow_download = allow_download
        self._info = ModelInfo("faster-whisper", model_name, version, "faster-whisper", license_name, (device,), True, "Local model path; downloads disabled unless explicitly enabled")
        if not Path(self.model_path).exists() and not allow_download:
            raise FileNotFoundError("Local Whisper model path not found; download or select a model explicitly first")
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("Install the optional dependency with: pip install -e '.[ai-speech]'") from exc
        self._model = WhisperModel(self.model_path, device=device, compute_type=compute_type, local_files_only=not allow_download)

    @property
    def model_info(self) -> ModelInfo: return self._info

    def transcribe(self, audio_path: str, language: str | None = None) -> Transcription:
        source = Path(audio_path).expanduser()
        if not source.is_file(): raise FileNotFoundError(source)
        segments, info = self._model.transcribe(str(source), language=language, word_timestamps=True, vad_filter=True)
        output = []
        for segment in segments:
            words = tuple(Word(w.word.strip(), float(w.start), float(w.end), float(w.probability) if w.probability is not None else None) for w in (segment.words or []) if w.word.strip())
            if segment.text.strip(): output.append(TranscriptSegment(segment.text.strip(), float(segment.start), float(segment.end), words=words))
        return Transcription(str(source.resolve()), getattr(info, "language", language), tuple(output), self._info)
