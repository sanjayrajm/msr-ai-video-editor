"""Integrated Phase 02B audio studio: SFX placement, persistence, isolation and mixing."""
from __future__ import annotations
from pathlib import Path
from uuid import uuid4
from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtGui import QDrag
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (QComboBox,QDoubleSpinBox,QFileDialog,QFormLayout,QHBoxLayout,
 QLabel,QListWidget,QListWidgetItem,QMessageBox,QPushButton,QSplitter,QVBoxLayout,QWidget,QLineEdit)
from creative.assets import AssetCatalog
from creative.audio.isolation import LocalDemucsIsolation, NeuralIsolationError
from creative.audio.mixer import AudioMixError, MixSettings, render_audio_mix
from creative.audio.project import AudioProject, AudioTrack, load_audio_project, save_audio_project
from creative.audio.sfx import SFXCatalog, SFXCategory
from creative.audio.timeline import MIME_SFX_ASSET, encode_sfx_drag, decode_sfx_drag, placement_from_drop

class _SFXList(QListWidget):
    def startDrag(self, supported_actions):
        item=self.currentItem()
        if item is None: return
        mime=QMimeData(); mime.setData(MIME_SFX_ASSET,encode_sfx_drag(str(item.data(Qt.ItemDataRole.UserRole))))
        drag=QDrag(self); drag.setMimeData(mime); drag.exec(Qt.DropAction.CopyAction)

class _PlacementList(QListWidget):
    def __init__(self,owner):
        super().__init__(owner); self.owner=owner; self.setAcceptDrops(True)
        self.setMinimumWidth(720)
        self.setDragDropMode(QListWidget.DragDropMode.DropOnly)
    def dragEnterEvent(self,event):
        event.acceptProposedAction() if event.mimeData().hasFormat(MIME_SFX_ASSET) else event.ignore()
    def dragMoveEvent(self,event):
        event.acceptProposedAction() if event.mimeData().hasFormat(MIME_SFX_ASSET) else event.ignore()
    def dropEvent(self,event):
        try:
            asset_id=decode_sfx_drag(bytes(event.mimeData().data(MIME_SFX_ASSET)))
            x_position=max(0.0,float(event.position().x()))
            placement=placement_from_drop(asset_id,x_position=x_position,pixels_per_second=48.0,
                frame_rate_num=self.owner.project.frame_rate_num,frame_rate_den=self.owner.project.frame_rate_den)
            self.owner.project.placements.append(placement); self.owner.refresh_placements()
            event.acceptProposedAction()
        except (ValueError,TypeError) as exc:
            self.owner.status.setText(f"Drop rejected: {exc}"); event.ignore()

class AudioStudioPanel(QWidget):
    """Local audio workspace; optional neural models are never downloaded automatically."""
    def __init__(self,parent=None,catalog_directory: str|Path|None=None):
        super().__init__(parent)
        self.catalog=SFXCatalog(AssetCatalog(catalog_directory or Path.home()/".msr-video-editor"/"assets"))
        self.project=AudioProject(str(uuid4()),"Untitled Audio",30,1); self.project_path=None
        self.player=QMediaPlayer(self); self.output=QAudioOutput(self); self.player.setAudioOutput(self.output)
        self.output.setVolume(0.8)
        root=QVBoxLayout(self)
        root.addWidget(QLabel("<h2>Audio Studio · Phase 02B</h2><p>Local SFX, frame-based placement, vocal isolation and mastering</p>"))
        actions=QHBoxLayout()
        for label,callback in (("Import SFX…",self.import_sfx),("Add audio track…",self.add_audio_track),("Send SFX to video timeline",self.sync_to_video_timeline),("Save project…",self.save_project),
          ("Open project…",self.open_project),("Preview",self.preview),("Stop",self.player.stop)):
            button=QPushButton(label); button.clicked.connect(callback); actions.addWidget(button)
        root.addLayout(actions)
        splitter=QSplitter(Qt.Orientation.Horizontal)
        left=QWidget(); ll=QVBoxLayout(left)
        self.search=QLineEdit(); self.search.setPlaceholderText("Search SFX"); self.search.textChanged.connect(self.refresh_catalog)
        self.category=QComboBox(); self.category.addItem("All categories",None)
        for category in SFXCategory: self.category.addItem(category.value.title(),category)
        self.category.currentIndexChanged.connect(self.refresh_catalog)
        ll.addWidget(self.search); ll.addWidget(self.category)
        self.assets=_SFXList(); self.assets.setDragEnabled(True); self.assets.itemDoubleClicked.connect(lambda _item:self.preview())
        ll.addWidget(self.assets); splitter.addWidget(left)
        right=QWidget(); rl=QVBoxLayout(right)
        rl.addWidget(QLabel("SFX timeline · drop horizontally to set time · 48 px = 1 second"))
        self.placements=_PlacementList(self); rl.addWidget(self.placements)
        remove=QPushButton("Remove selected placement"); remove.clicked.connect(self.remove_placement); rl.addWidget(remove)
        form=QFormLayout()
        self.master_gain=self._spin(-60,24,0,0.5); self.lufs=self._spin(-30,-5,-16,0.5); self.true_peak=self._spin(-9,0,-1.5,0.5)
        form.addRow("Master gain (dB)",self.master_gain); form.addRow("Target loudness (LUFS)",self.lufs); form.addRow("True peak (dBTP)",self.true_peak)
        rl.addLayout(form)
        mix=QPushButton("Render mastered mix…"); mix.clicked.connect(self.render_mix); rl.addWidget(mix)
        self.model_path=QLineEdit(); browse=QPushButton("Choose local Demucs model folder…"); browse.clicked.connect(self.choose_model)
        self.device=QComboBox(); self.device.addItems(["cpu","cuda"])
        isolation=QFormLayout(); isolation.addRow("Model repository",self.model_path); isolation.addRow(browse); isolation.addRow("Device",self.device); rl.addLayout(isolation)
        isolate=QPushButton("Isolate vocals…"); isolate.clicked.connect(self.isolate_vocals); rl.addWidget(isolate)
        splitter.addWidget(right); root.addWidget(splitter,1)
        self.status=QLabel("Ready. Imported third-party SFX remain review_required until rights are verified.")
        self.status.setWordWrap(True); root.addWidget(self.status); self.refresh_catalog()
    @staticmethod
    def _spin(minimum,maximum,value,step):
        control=QDoubleSpinBox(); control.setRange(minimum,maximum); control.setValue(value); control.setSingleStep(step); control.setDecimals(1); return control
    def refresh_catalog(self,*_):
        self.assets.clear()
        try:
            for item in self.catalog.search(self.search.text(),category=self.category.currentData()):
                rights="CLEARED" if item.distribution_ready else "REVIEW REQUIRED"
                row=QListWidgetItem(f"{item.asset.name} · {item.category.value} · {rights}")
                row.setData(Qt.ItemDataRole.UserRole,item.asset.asset_id); self.assets.addItem(row)
            self.status.setText(f"{self.assets.count()} SFX item(s) in local catalog.")
        except Exception as exc: self.status.setText(f"Catalog error: {exc}")
    def import_sfx(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Import SFX","","Audio (*.wav *.mp3 *.flac *.ogg *.m4a *.opus)")
        for path in paths:
            source=Path(path); asset_id=f"{source.stem.lower().replace(' ','-')}-{uuid4().hex[:8]}"
            self.catalog.import_sfx(source,asset_id=asset_id,name=source.stem,category=SFXCategory.OTHER,
                source=f"User import: {source.name}",author="Unknown",license_id="unverified-user-supplied",
                allowed_uses=("personal",),rights_status="review_required")
        self.refresh_catalog()
    def preview(self):
        item=self.assets.currentItem()
        if item is None: return
        try:
            record=self.catalog.assets.get(item.data(Qt.ItemDataRole.UserRole))
            media=(self.catalog.assets.directory/record.relative_path).resolve(strict=True)
            self.player.setSource(QUrl.fromLocalFile(str(media))); self.player.play()
            self.status.setText(f"Previewing {record.name}")
        except Exception as exc: QMessageBox.warning(self,"Preview unavailable",str(exc))
    def refresh_placements(self):
        self.placements.clear()
        for i,p in enumerate(self.project.placements):
            self.placements.addItem(f"{i+1}. {p.asset_id} · frame {p.start_frame} · {p.duration_frames} frames · {p.gain_db:.1f} dB")
    def remove_placement(self):
        i=self.placements.currentRow()
        if 0<=i<len(self.project.placements): self.project.placements.pop(i); self.refresh_placements()
    def sync_to_video_timeline(self):
        window=self.window()
        timeline_panel=getattr(window,"timeline_panel",None)
        if timeline_panel is None or timeline_panel.sequence is None:
            QMessageBox.information(self,"Video timeline unavailable","Open a video project before syncing SFX placements.")
            return
        try:
            asset_paths={}
            for placement in self.project.placements:
                record=self.catalog.assets.get(placement.asset_id)
                asset_paths[placement.asset_id]=str((self.catalog.assets.directory/record.relative_path).resolve(strict=True))
            added=timeline_panel.import_audio_studio_placements(self.project.placements,asset_paths)
            self.status.setText(f"Synced {added} SFX placement(s) to the video timeline.")
        except (OSError,ValueError,KeyError) as exc:
            QMessageBox.warning(self,"SFX timeline sync failed",str(exc))

    def add_audio_track(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Add audio tracks","","Audio (*.wav *.mp3 *.flac *.ogg *.m4a *.opus *.aac)")
        for path in paths:
            source=Path(path).resolve()
            self.project.tracks.append(AudioTrack(uuid4().hex,source.stem,str(source)))
        self.status.setText(f"{len(self.project.tracks)} audio track(s) ready for mix.")
    def save_project(self):
        path,_=QFileDialog.getSaveFileName(self,"Save audio project",str(self.project_path or "audio-project.msraudio"),"MSR Audio Project (*.msraudio)")
        if not path:return
        try:
            self.project.master_gain_db=self.master_gain.value()
            self.project.target_loudness_lufs=self.lufs.value()
            self.project.true_peak_db=self.true_peak.value()
            save_audio_project(self.project,path); self.project_path=Path(path); self.status.setText(f"Project saved: {path}")
        except (OSError,ValueError) as exc: QMessageBox.warning(self,"Save failed",str(exc))
    def open_project(self):
        path,_=QFileDialog.getOpenFileName(self,"Open audio project","","MSR Audio Project (*.msraudio *.json)")
        if not path:return
        try:
            self.project=load_audio_project(path); self.project_path=Path(path)
            self.master_gain.setValue(self.project.master_gain_db)
            self.lufs.setValue(self.project.target_loudness_lufs)
            self.true_peak.setValue(self.project.true_peak_db)
            self.refresh_placements()
            self.status.setText(f"Project restored: {path}")
        except (OSError,ValueError,KeyError,TypeError) as exc: QMessageBox.warning(self,"Open failed",str(exc))
    def choose_model(self):
        path=QFileDialog.getExistingDirectory(self,"Select pre-installed Demucs model repository")
        if path:self.model_path.setText(path)
    def isolate_vocals(self):
        source,_=QFileDialog.getOpenFileName(self,"Choose source audio","","Audio (*.wav *.mp3 *.flac *.m4a *.ogg)")
        if not source:return
        dest,_=QFileDialog.getSaveFileName(self,"Save vocal stem",str(Path(source).with_name(Path(source).stem+"_vocals.wav")),"WAV (*.wav)")
        if not dest:return
        try:
            backend=LocalDemucsIsolation(self.model_path.text(),device=self.device.currentText())
            self.status.setText(f"Voice isolation capability: {backend.capability.state.value}")
            result=backend.isolate_voice(source,dest); self.status.setText(f"Vocal stem rendered: {result}")
        except (NeuralIsolationError,OSError,ValueError) as exc: QMessageBox.warning(self,"Voice isolation unavailable or failed",str(exc))
    def render_mix(self):
        if not self.project.tracks and not self.project.placements:
            QMessageBox.information(self,"No audio tracks","Add audio tracks or place SFX before rendering."); return
        dest,_=QFileDialog.getSaveFileName(self,"Export mastered mix","mastered-mix.wav","Audio (*.wav *.flac *.mp3 *.m4a *.ogg *.opus)")
        if not dest:return
        try:
            settings=MixSettings(target_loudness_lufs=self.lufs.value(),true_peak_db=self.true_peak.value())
            self.project.master_gain_db=self.master_gain.value()
            self.project.target_loudness_lufs=self.lufs.value()
            self.project.true_peak_db=self.true_peak.value()
            mix_tracks=list(self.project.tracks)
            for index,placement in enumerate(self.project.placements):
                record=self.catalog.assets.get(placement.asset_id)
                source=(self.catalog.assets.directory/record.relative_path).resolve(strict=True)
                mix_tracks.append(AudioTrack(
                    track_id=f"sfx-{index}-{placement.asset_id}",name=record.name,
                    source_path=str(source),start_frame=placement.start_frame,
                    gain_db=placement.gain_db,duration_frames=placement.duration_frames,
                    fade_in_frames=placement.fade_in_frames,fade_out_frames=placement.fade_out_frames,
                ))
            if not mix_tracks:
                QMessageBox.information(self,"No audio tracks","Add audio tracks or place SFX before rendering.")
                return
            result=render_audio_mix(mix_tracks,dest,settings=settings,master_gain_db=self.master_gain.value(),
                frame_rate_num=self.project.frame_rate_num,frame_rate_den=self.project.frame_rate_den)
            self.status.setText(f"Mastered mix exported: {result}")
        except (AudioMixError,ValueError,OSError) as exc: QMessageBox.warning(self,"Mix failed",str(exc))
