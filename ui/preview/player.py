"""Qt Multimedia preview with optional asynchronously rendered creative looks."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QProcess, QTemporaryDir
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel,
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

from creative.render.preview import build_preview_proxy_args
from creative.render.settings import build_video_filter_chain


class PreviewPlayer(QWidget):
    """Playback widget that can preview the export filter contract via a proxy.

    Processed previews are rendered to a disposable low-resolution proxy in the
    background. The original media is never modified and remains the source used
    when the look preview is disabled or proxy generation fails.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self._source_path: Path | None = None
        self._preview_dir: QTemporaryDir | None = None
        self._preview_process = QProcess(self)
        self._preview_process.finished.connect(self._preview_finished)
        self._preview_process.errorOccurred.connect(self._preview_error)
        self._preview_position = 0
        self._preview_was_playing = False
        self._preview_pending = False

        root = QVBoxLayout(self)
        self.video = QVideoWidget()
        self.player.setVideoOutput(self.video)
        root.addWidget(self.video, 1)

        controls = QHBoxLayout()
        self.play = QPushButton("Play")
        self.play.clicked.connect(self._toggle)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.time = QLabel("00:00 / 00:00")
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.valueChanged.connect(lambda value: self.audio.setVolume(value / 100))
        previous = QPushButton("−1 frame")
        previous.clicked.connect(lambda: self.player.setPosition(max(0, self.player.position() - 33)))
        following = QPushButton("+1 frame")
        following.clicked.connect(lambda: self.player.setPosition(self.player.position() + 33))
        self.original_button = QPushButton("Original")
        self.original_button.clicked.connect(self.disable_video_look)
        for widget in (
            self.play, previous, following, self.seek, self.time,
            QLabel("Vol"), self.volume, self.original_button,
        ):
            controls.addWidget(widget)
        root.addLayout(controls)

        self.player.positionChanged.connect(self._position)
        self.player.durationChanged.connect(lambda duration: self.seek.setRange(0, duration))
        self.player.playbackStateChanged.connect(
            lambda state: self.play.setText(
                "Pause" if state == QMediaPlayer.PlaybackState.PlayingState else "Play"
            )
        )

    def open_media(self, path: str | Path) -> None:
        self._stop_preview_process()
        self._source_path = Path(path).expanduser().resolve()
        self.player.setSource(QUrl.fromLocalFile(str(self._source_path)))
        self.player.play()

    def set_video_look(self, effects=(), color_correction=None, lut_path=None, ffmpeg=None) -> None:
        """Render the shared effect/color/LUT chain to a proxy without blocking UI."""
        if self._source_path is None:
            raise ValueError("Open a video before enabling processed preview")
        chain = build_video_filter_chain(effects, color_correction, lut_path)
        if not chain:
            self.disable_video_look()
            return
        self._stop_preview_process()
        self._preview_position = self.player.position()
        self._preview_was_playing = (
            self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )
        self._preview_pending = True
        self._preview_dir = QTemporaryDir()
        if not self._preview_dir.isValid():
            self._preview_pending = False
            raise RuntimeError("Could not create a temporary preview directory")
        output = Path(self._preview_dir.path()) / "processed-preview.mp4"
        try:
            args = build_preview_proxy_args(self._source_path, output, chain, ffmpeg)
        except Exception:
            self._preview_pending = False
            self._preview_dir = None
            raise
        self._preview_process.start(args[0], args[1:])

    def disable_video_look(self) -> None:
        was_pending = self._preview_pending
        was_playing = (
            self._preview_was_playing if was_pending
            else self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )
        position = self._preview_position if was_pending else self.player.position()
        self._stop_preview_process()
        if self._source_path is None:
            return
        self.player.setSource(QUrl.fromLocalFile(str(self._source_path)))
        self.player.setPosition(position)
        if was_playing:
            self.player.play()
        else:
            self.player.pause()

    def _stop_preview_process(self) -> None:
        if self._preview_process.state() != QProcess.ProcessState.NotRunning:
            self._preview_process.kill()
            self._preview_process.waitForFinished(2000)
        self._preview_pending = False
        self._preview_dir = None

    def _preview_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        if not self._preview_pending or self._preview_dir is None:
            return
        output = Path(self._preview_dir.path()) / "processed-preview.mp4"
        self._preview_pending = False
        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0 or not output.is_file():
            self.disable_video_look()
            return
        self.player.setSource(QUrl.fromLocalFile(str(output)))
        self.player.setPosition(self._preview_position)
        if self._preview_was_playing:
            self.player.play()
        else:
            self.player.pause()

    def _preview_error(self, _error) -> None:
        """Return to the original source when FFmpeg cannot start or continue."""
        if self._preview_pending:
            self.disable_video_look()

    def _toggle(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _position(self, position: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(position)

        def stamp(milliseconds: int) -> str:
            return f"{milliseconds // 60000:02d}:{(milliseconds // 1000) % 60:02d}"

        self.time.setText(f"{stamp(position)} / {stamp(self.player.duration())}")
