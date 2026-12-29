"""Opt-in, offline Demucs vocal isolation adapter.

The adapter requires an explicitly supplied local model repository. It never
downloads weights and never treats ordinary denoising as neural isolation.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

from creative.audio.voice import CapabilityState, VoiceCapability


class NeuralIsolationError(RuntimeError):
    pass


class LocalDemucsIsolation:
    """Run a locally installed Demucs CLI with a pre-provisioned model repository."""

    def __init__(self, model_repository: str | Path, *, model_name: str = "htdemucs",
                 executable: str | None = None, device: str = "cpu") -> None:
        self.model_repository = Path(model_repository).expanduser().resolve()
        self.model_name = model_name
        self.executable = executable or shutil.which("demucs")
        if device not in {"cpu", "cuda"}:
            raise ValueError("Demucs device must be cpu or cuda.")
        self.device = device

    @property
    def capability(self) -> VoiceCapability:
        if not self.executable:
            return VoiceCapability("voice_isolation", CapabilityState.OPTIONAL_DEPENDENCY_MISSING,
                                   "Demucs", "Install Demucs CLI in the application environment.")
        if not self.model_repository.is_dir():
            return VoiceCapability("voice_isolation", CapabilityState.MODEL_NOT_INSTALLED,
                                   "Demucs", "Configure a local model repository; network downloads are disabled.")
        return VoiceCapability("voice_isolation", CapabilityState.AVAILABLE,
                               "Demucs", f"Local model repository: {self.model_repository}")

    def isolate_voice(self, source_path: str, output_path: str, *,
                      cancel_token: object | None = None) -> str:
        source = Path(source_path).expanduser().resolve(strict=True)
        destination = Path(output_path).expanduser().resolve()
        if not source.is_file():
            raise NeuralIsolationError("Source must be a regular media file.")
        if source == destination:
            raise NeuralIsolationError("Vocal stem output must differ from the source.")
        if self.capability.state is not CapabilityState.AVAILABLE:
            raise NeuralIsolationError(self.capability.detail)
        if destination.suffix.lower() != ".wav":
            raise NeuralIsolationError("Neural vocal stems are exported as WAV files.")
        if cancel_token is not None and getattr(cancel_token, "cancelled", False):
            raise NeuralIsolationError("Voice isolation was cancelled.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="msr-demucs-") as work:
            command = [str(self.executable), "--repo", str(self.model_repository),
                       "-n", self.model_name, "--device", self.device,
                       "--two-stems", "vocals", "-o", work, str(source)]
            try:
                result = subprocess.run(command, capture_output=True, text=True, check=False)
            except OSError as exc:
                raise NeuralIsolationError(str(exc)) from exc
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "Demucs failed")[-4000:]
                raise NeuralIsolationError(detail)
            candidates = list(Path(work).rglob("vocals.wav"))
            if len(candidates) != 1 or candidates[0].stat().st_size == 0:
                raise NeuralIsolationError("Demucs completed without a valid vocals.wav stem.")
            if cancel_token is not None and getattr(cancel_token, "cancelled", False):
                raise NeuralIsolationError("Voice isolation was cancelled.")
            temporary = destination.with_name(f".{destination.stem}.tmp.wav")
            try:
                shutil.copyfile(candidates[0], temporary)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
        return str(destination)
