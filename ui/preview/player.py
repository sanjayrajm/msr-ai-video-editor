"""Qt Multimedia preview with seek, frame stepping and volume controls."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt,QUrl
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QSlider,QLabel,QFileDialog,QMessageBox
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

class PreviewPlayer(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.player=QMediaPlayer(self); self.audio=QAudioOutput(self); self.player.setAudioOutput(self.audio)
        root=QVBoxLayout(self); self.video=QVideoWidget(); self.player.setVideoOutput(self.video); root.addWidget(self.video,1)
        controls=QHBoxLayout(); self.play=QPushButton("Play"); self.play.clicked.connect(self._toggle); self.seek=QSlider(Qt.Orientation.Horizontal); self.seek.sliderMoved.connect(self.player.setPosition); self.time=QLabel("00:00 / 00:00")
        self.volume=QSlider(Qt.Orientation.Horizontal); self.volume.setRange(0,100); self.volume.setValue(80); self.volume.valueChanged.connect(lambda v:self.audio.setVolume(v/100))
        prev=QPushButton("−1 frame"); prev.clicked.connect(lambda:self.player.setPosition(max(0,self.player.position()-33)))
        nxt=QPushButton("+1 frame"); nxt.clicked.connect(lambda:self.player.setPosition(self.player.position()+33))
        for w in (self.play,prev,nxt,self.seek,self.time,QLabel("Vol"),self.volume): controls.addWidget(w)
        root.addLayout(controls); self.player.positionChanged.connect(self._position); self.player.durationChanged.connect(lambda d:self.seek.setRange(0,d)); self.player.playbackStateChanged.connect(lambda s:self.play.setText("Pause" if s==QMediaPlayer.PlaybackState.PlayingState else "Play"))
    def open_media(self,path: str | Path): self.player.setSource(QUrl.fromLocalFile(str(Path(path).resolve()))); self.player.play()
    def _toggle(self): self.player.pause() if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState else self.player.play()
    def _position(self,pos):
        if not self.seek.isSliderDown(): self.seek.setValue(pos)
        def stamp(ms): return f"{ms//60000:02d}:{(ms//1000)%60:02d}"
        self.time.setText(f"{stamp(pos)} / {stamp(self.player.duration())}")
