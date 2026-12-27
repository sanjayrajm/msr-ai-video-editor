"""Media browser, import/relink controls and metadata inspector."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QListWidget,QLineEdit,QComboBox,QLabel,QFileDialog,QMessageBox,QSplitter,QTextEdit
from media.importer.service import MediaImporter
from media.models import MediaAsset
from media.repository import MediaRepository
from media.probe.service import MediaProbe

class MediaBrowserPanel(QWidget):
    asset_selected = Signal(str)
    def __init__(self, repository: MediaRepository, importer: MediaImporter, parent=None):
        super().__init__(parent); self.repository=repository; self.importer=importer; self.project_id=None; self.assets=[]
        root=QVBoxLayout(self); bar=QHBoxLayout(); self.search=QLineEdit(); self.search.setPlaceholderText("Search media…"); self.search.textChanged.connect(self.refresh)
        self.kind=QComboBox(); self.kind.addItems(["all","video","audio","image","subtitle"]); self.kind.currentTextChanged.connect(self.refresh)
        self.sort=QComboBox(); self.sort.addItems(["name","duration","newest"]); self.sort.currentTextChanged.connect(self.refresh)
        add=QPushButton("Import media"); add.clicked.connect(self._import)
        relink=QPushButton("Relink missing"); relink.clicked.connect(self._relink)
        for w in (self.search,self.kind,self.sort,add,relink): bar.addWidget(w)
        root.addLayout(bar); split=QSplitter(Qt.Orientation.Horizontal); self.list=QListWidget(); self.list.currentRowChanged.connect(self._inspect); split.addWidget(self.list)
        self.details=QTextEdit(); self.details.setReadOnly(True); split.addWidget(self.details); root.addWidget(split)
    def set_project(self, project_id: str): self.project_id=project_id; self.refresh()
    def refresh(self, *_):
        self.list.clear(); self.assets=[]
        if not self.project_id: return
        self.assets=self.repository.list_for_project(self.project_id,self.search.text(),self.kind.currentText(),self.sort.currentText())
        for asset in self.assets: self.list.addItem(f"[{asset.media_type}] {Path(asset.original_path).name}  ·  {asset.import_status}")
    def _import(self):
        if not self.project_id: QMessageBox.information(self,"Open a project","Create or open a project before importing media."); return
        paths,_=QFileDialog.getOpenFileNames(self,"Import media",str(Path.home()),"Media files (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.mp3 *.wav *.aac *.m4a *.flac *.ogg *.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.srt *.vtt *.ass);;All files (*)")
        if not paths: return
        try: self.importer.import_files(paths,self.project_id); self.refresh()
        except Exception as exc: QMessageBox.warning(self,"Import failed",str(exc))
    def _inspect(self,row: int):
        if row<0 or row>=len(self.assets): self.details.clear(); return
        a=self.assets[row]; self.asset_selected.emit(a.original_path); m=a.metadata
        self.details.setPlainText("\n".join([f"Name: {Path(a.original_path).name}",f"Path: {a.original_path}",f"Type: {a.media_type}",f"Status: {a.import_status}",f"Size: {m.size_bytes:,} bytes",f"Duration: {m.duration:.3f} s",f"Video: {m.video_codec or '—'}",f"Resolution: {m.width or '—'} × {m.height or '—'}",f"Frame rate: {m.frame_rate_num}/{m.frame_rate_den}" if m.frame_rate_num else "Frame rate: —",f"Pixel format: {m.pixel_format or '—'}",f"Audio: {m.audio_codec or '—'}",f"Sample rate: {m.sample_rate or '—'}",f"Channels: {m.channels or '—'}",f"Fingerprint: {a.fingerprint}"]))
    def _relink(self):
        row=self.list.currentRow()
        if row<0 or row>=len(self.assets): return
        asset=self.assets[row]; path,_=QFileDialog.getOpenFileName(self,"Relink media",str(Path.home()))
        if not path: return
        try: self.importer.relink(asset,path); self.refresh()
        except Exception as exc: QMessageBox.warning(self,"Relink failed",str(exc))
