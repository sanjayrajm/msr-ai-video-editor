"""First multitrack timeline UI with frame-based clip editing and undo/redo."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QListWidget,QComboBox,QLabel,QSpinBox,QMessageBox,QInputDialog,QSplitter,QFileDialog
from timeline.model.entities import Sequence,Track,Clip,Marker
from timeline.model.nested import NestedSequenceRef
from timeline.operations.editing import insert_clip,move_clip,trim_clip,split_clip,duplicate_clip,delete_clip,ripple_delete,slip_clip,roll_edit,snap_frame,snapping_points,group_clips,set_keyframe
from timeline.commands.base import CallableCommand, SnapshotCommand
from timeline.service import TimelineService
from timeline.serialization.repository import TimelineRepository
from timeline.compiler.compiler import TimelineCompiler
from timeline.validation.validator import TimelineValidator
from ui.timeline.canvas import TimelineCanvas

class TimelinePanel(QWidget):
    def __init__(self,media_repository,parent=None):
        super().__init__(parent); self.media_repository=media_repository; self.project=None; self.sequence=None; self.repository=TimelineRepository(); self.service=None; self.selected_clip_id=None; self.selected_nested_id=None
        root=QVBoxLayout(self); top=QHBoxLayout()
        self.sequence_name=QLabel("No sequence"); self.sequence_choice=QComboBox(); self.sequence_choice.currentIndexChanged.connect(self._select_sequence); self.track_choice=QComboBox(); self.media_choice=QComboBox()
        self.position=QSpinBox(); self.position.setRange(0,10_000_000); self.position.setPrefix("Frame ")
        self.add_track=QPushButton("Add track"); self.add_track.clicked.connect(self._add_track); self.create_child_sequence=QPushButton("Create child sequence"); self.create_child_sequence.clicked.connect(self._create_child_sequence); self.add_nested_sequence=QPushButton("Add nested sequence"); self.add_nested_sequence.clicked.connect(self._add_nested_sequence)
        self.add_clip=QPushButton("Add media"); self.add_clip.clicked.connect(self._add_clip)
        self.refresh_media_button=QPushButton("Refresh media"); self.refresh_media_button.clicked.connect(self._refresh_media)
        for w in (self.sequence_name,self.sequence_choice,self.track_choice,self.media_choice,self.position,self.add_track,self.create_child_sequence,self.add_nested_sequence,self.add_clip,self.refresh_media_button): top.addWidget(w)
        root.addLayout(top)
        self.canvas=TimelineCanvas(); self.canvas.clipActivated.connect(self._canvas_select); self.canvas.clipMoved.connect(self._canvas_move); self.canvas.nestedActivated.connect(self._canvas_nested_select); self.canvas.nestedMoved.connect(self._canvas_nested_move); root.addWidget(self.canvas,2)
        split=QSplitter(Qt.Orientation.Vertical); self.track_list=QListWidget(); split.addWidget(self.track_list)
        self.track_list.currentRowChanged.connect(self._select_track)
        self.clip_list=QListWidget(); self.clip_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection); self.clip_list.currentRowChanged.connect(self._select_clip); split.addWidget(self.clip_list); root.addWidget(split,1)
        tools=QHBoxLayout()
        for label,callback in [("Move to frame",self._move),("Trim out",self._trim),("Split",self._split),("Duplicate",self._duplicate),("Delete",self._delete),("Move nested",self._move_nested),("Trim nested",self._trim_nested),("Delete nested",self._delete_nested),("Ripple delete",self._ripple_delete),("Slip",self._slip),("Roll boundary",self._roll),("Group selected",self._group),("Keyframe opacity",self._keyframe),("Lock track",self._lock_track),("Mute track",self._mute_track),("Toggle visibility",self._visibility),("Toggle solo",self._solo_track),("Undo",self._undo),("Redo",self._redo),("Add marker",self._marker),("Validate",self._validate),("Compile IR",self._compile),("Clip opacity",self._set_clip_opacity),("Clip transform",self._set_clip_transform),("Track up",lambda:self._move_track(-1)),("Track down",lambda:self._move_track(1)),("Export MP4",self._export)]:
            b=QPushButton(label); b.clicked.connect(callback); tools.addWidget(b)
        root.addLayout(tools); self.status=QLabel("Create or open a project to begin."); root.addWidget(self.status)
    def set_project(self,project):
        self.project=project; self.sequence=self.repository.load(project)
        if self.sequence is None:
            self.sequence=Sequence.create(project.name,project.fps_num,project.fps_den,project.width,project.height)
            self.sequence.tracks=[Track.create("V1","video"),Track.create("A1","audio")]
            self.repository.save(project,self.sequence)
        self.active_sequence_id=self.sequence.id; self.service=TimelineService(self.sequence,self._on_timeline_changed); self._refresh_media(); self.refresh()
    def _refresh_media(self):
        self.media_choice.clear()
        if not self.project or not self.media_repository: return
        for asset in self.media_repository.list_for_project(self.project.id):
            self.media_choice.addItem(f"{asset.media_type}: {asset.original_path}",asset)
    def _save_active_sequence(self):
        if not self.project or not self.sequence:
            return
        primary = self.repository.load(self.project)
        self.repository.save_sequence(
            self.project, self.sequence,
            primary=bool(primary and self.sequence.id == primary.id),
        )

    def _on_timeline_changed(self):
        self._save_active_sequence()
        self.refresh()

    def refresh(self):
        if not self.sequence: return
        self.sequence_name.setText(f"{self.sequence.name} · {self.sequence.fps_num}/{self.sequence.fps_den} fps · {self.sequence.duration_frames} frames")
        selected_sequence=self.active_sequence_id
        self.sequence_choice.blockSignals(True); self.sequence_choice.clear()
        primary=self.repository.load(self.project) if self.project else None
        if primary: self.sequence_choice.addItem(f"Primary · {primary.name}",primary.id)
        if self.project:
            for sequence_id in self.project.sequences:
                child=self.repository.load_sequence(self.project,sequence_id)
                if child: self.sequence_choice.addItem(f"Nested · {child.name}",child.id)
        selected_index=self.sequence_choice.findData(selected_sequence)
        if selected_index>=0: self.sequence_choice.setCurrentIndex(selected_index)
        self.sequence_choice.blockSignals(False)
        current_track=self.track_choice.currentData(); self.track_choice.clear(); self.track_list.clear()
        for track in self.sequence.tracks:
            self.track_choice.addItem(f"{track.name} ({track.kind})",track.id); self.track_list.addItem(f"{track.name} · {len(track.clips)} clips {'🔒' if track.locked else ''}")
        if current_track:
            index=self.track_choice.findData(current_track)
            if index>=0: self.track_choice.setCurrentIndex(index)
        self.clip_list.clear()
        track=self._current_track()
        if track:
            for clip in track.clips: self.clip_list.addItem(f"{clip.name} | start {clip.position} | source {clip.source_in}–{clip.source_out} | {clip.duration} frames")
        self.canvas.set_sequence(self.sequence)
        if self.selected_clip_id and track:
            for i,c in enumerate(track.clips):
                if c.id==self.selected_clip_id: self.clip_list.setCurrentRow(i); break

    def _select_sequence(self, index):
        if index < 0 or not self.project:
            return
        sequence_id = self.sequence_choice.itemData(index)
        if not sequence_id or sequence_id == getattr(self, "active_sequence_id", None):
            return
        sequence = self.repository.load_sequence(self.project, sequence_id)
        if sequence is None:
            return
        self.sequence = sequence
        self.active_sequence_id = sequence.id
        self.selected_clip_id = None
        self.selected_nested_id = None
        self.service = TimelineService(self.sequence, self._on_timeline_changed)
        self.refresh()

    def _create_child_sequence(self):
        if not self.project or not self.sequence:
            return
        name, ok = QInputDialog.getText(self, "Create child sequence", "Sequence name:")
        if not ok or not name.strip():
            return
        child = Sequence.create(
            name.strip(), self.sequence.fps_num, self.sequence.fps_den,
            self.sequence.width, self.sequence.height,
        )
        child.tracks = [Track.create("V1", "video"), Track.create("A1", "audio")]
        self.repository.save_sequence(self.project, child)
        self.status.setText(f"Created nested sequence: {child.name}")
        self.refresh()

    def _add_nested_sequence(self):
        if not self.project or not self.sequence:
            return
        children = []
        labels = []
        for sequence_id in self.project.sequences:
            child = self.repository.load_sequence(self.project, sequence_id)
            if child and child.id != self.sequence.id:
                children.append(child)
                labels.append(child.name)
        if not children:
            QMessageBox.information(self, "Nested sequence", "Create a child sequence first.")
            return
        choice, ok = QInputDialog.getItem(self, "Add nested sequence", "Child sequence:", labels, 0, False)
        if not ok:
            return
        child = children[labels.index(choice)]
        maximum = child.duration_frames
        if maximum <= 0:
            QMessageBox.warning(self, "Nested sequence", "Add clips to the child sequence before nesting it.")
            return
        source_in, ok = QInputDialog.getInt(self, "Nested source range", "Source in frame:", 0, 0, maximum - 1)
        if not ok:
            return
        source_out, ok = QInputDialog.getInt(self, "Nested source range", "Source out frame:", maximum, source_in + 1, maximum)
        if not ok:
            return
        position, ok = QInputDialog.getInt(self, "Nested placement", "Parent timeline position:", self.sequence.duration_frames, 0, 10_000_000)
        if not ok:
            return
        reference = NestedSequenceRef(
            child.id, position=position, source_in=source_in,
            source_out=source_out, name=child.name,
        )
        try:
            self.service.execute(SnapshotCommand(
                self.sequence, lambda: self.sequence.nested_sequence_refs.append(reference)
            ))
            self.status.setText(f"Added {child.name} at frame {position}.")
        except Exception as exc:
            QMessageBox.warning(self, "Cannot add nested sequence", str(exc))

    def _selected_nested(self):
        if not self.sequence or not self.selected_nested_id:
            return None
        return next((item for item in self.sequence.nested_sequence_refs if item.id == self.selected_nested_id), None)

    def _canvas_nested_select(self, reference_id, sequence_id):
        self.selected_nested_id = reference_id
        self.selected_clip_id = None
        reference = self._selected_nested()
        if reference:
            self.position.setValue(reference.position)
            self.status.setText(f"Selected nested sequence: {reference.name} · {reference.duration} frames")

    def _canvas_nested_move(self, reference_id, position):
        self.selected_nested_id = reference_id
        self.position.setValue(position)
        self._move_nested()

    def _move_nested(self):
        reference = self._selected_nested()
        if not reference or not self.service:
            return
        new_position = self.position.value()
        if new_position == reference.position:
            return
        try:
            self.service.execute(SnapshotCommand(self.sequence, lambda: setattr(reference, "position", new_position)))
            self.status.setText(f"Moved {reference.name} to frame {new_position}.")
        except Exception as exc:
            QMessageBox.warning(self, "Move nested sequence failed", str(exc))

    def _trim_nested(self):
        reference = self._selected_nested()
        if not reference or not self.service:
            return
        child = self.repository.load_sequence(self.project, reference.sequence_id) if self.project else None
        maximum = child.duration_frames if child else 0
        if maximum <= 0:
            QMessageBox.warning(self, "Trim nested sequence", "The referenced child sequence is unavailable or empty.")
            return
        source_in, ok = QInputDialog.getInt(
            self, "Trim nested sequence", "Source in frame:",
            reference.source_in, 0, maximum - 1
        )
        if not ok:
            return
        source_out, ok = QInputDialog.getInt(
            self, "Trim nested sequence", "Source out frame:",
            min(reference.source_out, maximum), source_in + 1, maximum
        )
        if not ok:
            return
        try:
            def trim():
                reference.source_in = source_in
                reference.source_out = source_out
            self.service.execute(SnapshotCommand(self.sequence, trim))
            self.status.setText(f"Trimmed {reference.name} to {source_out - source_in} frames.")
        except Exception as exc:
            QMessageBox.warning(self, "Trim nested sequence failed", str(exc))

    def _delete_nested(self):
        reference = self._selected_nested()
        if not reference or not self.service:
            return
        try:
            self.service.execute(SnapshotCommand(self.sequence, lambda: self.sequence.nested_sequence_refs.remove(reference)))
            self.selected_nested_id = None
            self.status.setText(f"Removed nested sequence: {reference.name}")
        except Exception as exc:
            QMessageBox.warning(self, "Delete nested sequence failed", str(exc))

    def _current_track(self):
        if not self.sequence: return None
        track_id=self.track_choice.currentData()
        return next((t for t in self.sequence.tracks if t.id==track_id),None)
    def _selected_clip(self):
        track=self._current_track()
        if not track or not self.selected_clip_id: return None
        return next((c for c in track.clips if c.id==self.selected_clip_id),None)
    def _canvas_select(self,track_id,clip_id):
        self.selected_nested_id = None
        index=self.track_choice.findData(track_id)
        if index>=0: self.track_choice.setCurrentIndex(index)
        self.selected_clip_id=clip_id
        track=self._current_track()
        if track:
            for i,clip in enumerate(track.clips):
                if clip.id==clip_id: self.clip_list.setCurrentRow(i); self.position.setValue(clip.position); break
    def _canvas_move(self,track_id,clip_id,position):
        self._canvas_select(track_id,clip_id); self.position.setValue(position); self._move()
    def _select_track(self,row):
        if row>=0 and row<self.track_choice.count(): self.track_choice.setCurrentIndex(row); self.selected_clip_id=None; self.refresh()
    def _select_clip(self,row):
        self.selected_nested_id = None
        track=self._current_track()
        if track and 0<=row<len(track.clips): self.selected_clip_id=track.clips[row].id; self.position.setValue(track.clips[row].position)
    def _add_track(self):
        if not self.sequence: return
        kind,ok=QInputDialog.getItem(self,"Track type","Type:",["video","audio"],0,False)
        if not ok: return
        track=Track.create(f"{kind.title()} {len(self.sequence.tracks)+1}",kind)
        self.service.execute(SnapshotCommand(self.sequence, lambda: self.sequence.tracks.append(track)))
    def _add_clip(self):
        track=self._current_track(); asset=self.media_choice.currentData()
        if not track or not asset: QMessageBox.information(self,"Select media","Import media and choose an asset and track first."); return
        if track.kind=="video" and asset.media_type not in {"video","image"}: QMessageBox.warning(self,"Track mismatch","Choose video or image media for a video track."); return
        if track.kind=="audio" and asset.media_type not in {"audio","video"}: QMessageBox.warning(self,"Track mismatch","Choose audio or video media for an audio track."); return
        fps=self.sequence.frame_rate; duration=max(1,round(asset.metadata.duration*float(fps))) if asset.metadata.duration else round(float(fps)*5)
        clip=Clip.create(asset.id,max(0,self.sequence.duration_frames),0,duration,asset.original_path.split("/")[-1].split("\\")[-1])
        try: self.service.execute(CallableCommand(lambda:insert_clip(track,clip),lambda:delete_clip(track,clip.id))); self.selected_clip_id=clip.id; self.refresh()
        except Exception as exc: QMessageBox.warning(self,"Cannot add clip",str(exc))
    def _move(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        old=clip.position; new=snap_frame(self.position.value(),snapping_points(self.sequence,clip.id),5)
        try: self.service.execute(CallableCommand(lambda:move_clip(track,clip.id,new),lambda:move_clip(track,clip.id,old)))
        except Exception as exc: QMessageBox.warning(self,"Move failed",str(exc))
    def _trim(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        old=clip.source_out; new,ok=QInputDialog.getInt(self,"Trim clip","New source-out frame:",old,clip.source_in+1,10_000_000)
        if ok:
            try: self.service.execute(CallableCommand(lambda:trim_clip(track,clip.id,source_out=new),lambda:trim_clip(track,clip.id,source_out=old)))
            except Exception as exc: QMessageBox.warning(self,"Trim failed",str(exc))
    def _split(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        frame=self.position.value()
        original_source_out = clip.source_out
        right=None
        def do():
            nonlocal right
            right=split_clip(track,clip.id,frame)
        def undo():
            if right:
                if right in track.clips:
                    track.clips.remove(right)
                clip.source_out = original_source_out
        try: self.service.execute(CallableCommand(do,undo))
        except Exception as exc: QMessageBox.warning(self,"Split failed",str(exc))
    def _duplicate(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        clone=None
        def do():
            nonlocal clone
            clone=duplicate_clip(track,clip.id)
        def undo():
            if clone: delete_clip(track,clone.id)
        try: self.service.execute(CallableCommand(do,undo))
        except Exception as exc: QMessageBox.warning(self,"Duplicate failed",str(exc))
    def _delete(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        index=track.clips.index(clip)
        self.service.execute(CallableCommand(lambda:delete_clip(track,clip.id),lambda:insert_clip(track,clip)))
        self.selected_clip_id=None
    def _ripple_delete(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        snapshot=[(item,item.position) for item in track.clips]
        def do(): ripple_delete(track,clip.id)
        def undo():
            track.clips.append(clip)
            for item,position in snapshot: item.position=position
            track.clips.sort(key=lambda item:item.position)
        self.service.execute(CallableCommand(do,undo)); self.selected_clip_id=None
    def _slip(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        delta,ok=QInputDialog.getInt(self,"Slip clip","Source frame offset:",0,-100000,100000)
        if ok and delta:
            try: self.service.execute(CallableCommand(lambda:slip_clip(track,clip.id,delta),lambda:slip_clip(track,clip.id,-delta)))
            except Exception as exc: QMessageBox.warning(self,"Slip failed",str(exc))
    def _roll(self):
        track=self._current_track(); clip=self._selected_clip()
        if not track or not clip: return
        adjacent=next((item for item in track.clips if item.end==clip.position),None)
        if adjacent is None: QMessageBox.information(self,"Roll edit","Select a clip with an adjacent clip immediately before it."); return
        delta,ok=QInputDialog.getInt(self,"Roll edit","Move edit boundary by frames:",0,-100000,100000)
        if ok and delta:
            try: self.service.execute(CallableCommand(lambda:roll_edit(track,adjacent.id,clip.id,delta),lambda:roll_edit(track,adjacent.id,clip.id,-delta)))
            except Exception as exc: QMessageBox.warning(self,"Roll failed",str(exc))
    def _group(self):
        track=self._current_track()
        if not track: return
        ids={track.clips[self.clip_list.row(item)].id for item in self.clip_list.selectedItems() if 0<=self.clip_list.row(item)<len(track.clips)}
        if len(ids)<2: QMessageBox.information(self,"Group clips","Select at least two clips on the same track."); return
        from timeline.model.entities import new_id
        group_id=new_id()
        self.service.execute(SnapshotCommand(self.sequence, lambda: group_clips([track],ids,group_id)))
        self.status.setText(f"Grouped {len(ids)} clips.")
    def _lock_track(self):
        track=self._current_track()
        if track:
            value=not track.locked
            self.service.execute(SnapshotCommand(self.sequence, lambda: setattr(track,"locked",value)))
            self.status.setText("Track locked." if value else "Track unlocked.")
    def _mute_track(self):
        track=self._current_track()
        if track:
            value=not track.muted
            self.service.execute(SnapshotCommand(self.sequence, lambda: setattr(track,"muted",value)))
            self.status.setText("Track muted." if value else "Track unmuted.")
    def _visibility(self):
        track=self._current_track()
        if track:
            value=not track.visible
            self.service.execute(SnapshotCommand(self.sequence, lambda: setattr(track,"visible",value)))
            self.status.setText("Track visible." if value else "Track hidden.")
    def _solo_track(self):
        """Toggle solo for the selected track; all track state changes are undoable."""
        track = self._current_track()
        if not track or not self.service:
            return
        value = not track.solo
        self.service.execute(
            SnapshotCommand(self.sequence, lambda: setattr(track, "solo", value))
        )
        self.status.setText("Track solo enabled." if value else "Track solo disabled.")
    def _keyframe(self):
        clip=self._selected_clip()
        if not clip: return
        value,ok=QInputDialog.getDouble(self,"Opacity keyframe","Opacity (0–1):",1.0,0.0,1.0,2)
        if ok:
            frame=max(0,self.position.value()-clip.position)
            self.service.execute(SnapshotCommand(self.sequence, lambda: set_keyframe(clip,"opacity",frame,value)))

    def _persist_clip_settings(self,clip):
        if self.project and self.sequence:
            self.repository.save(self.project,self.sequence)
            self.status.setText(f"Saved creative settings for {clip.name}.")

    def _set_clip_opacity(self):
        clip=self._selected_clip()
        if not clip: return
        current=float(clip.creative_settings.get("opacity",1.0))
        value,ok=QInputDialog.getDouble(self,"Clip opacity","Opacity (0–1):",current,0.0,1.0,2)
        if ok:
            self.service.execute(SnapshotCommand(self.sequence, lambda: clip.creative_settings.__setitem__("opacity",value)))

    def _set_clip_transform(self):
        clip=self._selected_clip()
        if not clip: return
        settings=clip.creative_settings
        x,ok=QInputDialog.getInt(self,"Clip transform","Horizontal offset (pixels):",int(settings.get("x",0)),-100000,100000)
        if not ok: return
        y,ok=QInputDialog.getInt(self,"Clip transform","Vertical offset (pixels):",int(settings.get("y",0)),-100000,100000)
        if not ok: return
        sx,ok=QInputDialog.getDouble(self,"Clip transform","Horizontal scale:",float(settings.get("scale_x",1.0)),0.05,8.0,2)
        if not ok: return
        sy,ok=QInputDialog.getDouble(self,"Clip transform","Vertical scale:",float(settings.get("scale_y",1.0)),0.05,8.0,2)
        if ok:
            values={"x":x,"y":y,"scale_x":sx,"scale_y":sy}
            self.service.execute(SnapshotCommand(self.sequence, lambda: settings.update(values)))

    def _move_track(self,direction):
        track=self._current_track()
        if not track or not self.sequence: return
        index=self.sequence.tracks.index(track)
        target=index+direction
        if not 0<=target<len(self.sequence.tracks): return
        def reorder():
            self.sequence.tracks[index],self.sequence.tracks[target]=self.sequence.tracks[target],self.sequence.tracks[index]
        self.service.execute(SnapshotCommand(self.sequence,reorder))
        self.status.setText(f"{track.name} compositing order updated.")
    def _undo(self):
        if self.service: self.service.undo()
    def _redo(self):
        if self.service: self.service.redo()
    def _marker(self):
        if not self.sequence: return
        from timeline.model.entities import new_id
        item=Marker(new_id(),self.position.value(),"Marker")
        self.service.execute(SnapshotCommand(self.sequence, lambda: self.sequence.markers.append(item)))
        self.status.setText(f"Marker added at frame {item.frame}")
    def import_audio_studio_placements(self,placements,asset_paths):
        if not self.sequence or not self.project:
            raise RuntimeError("Open a video project before syncing SFX placements")
        from creative.audio.timeline import append_sfx_placements_to_sequence
        added=append_sfx_placements_to_sequence(self.sequence,placements,asset_paths)
        self.repository.save(self.project,self.sequence)
        self.refresh()
        self.status.setText(f"Added {len(added)} Audio Studio SFX clip(s) to the video timeline.")
        return len(added)

    def _known_media_ids(self):
        known={a.id for a in self.media_repository.list_for_project(self.project.id)} if self.media_repository and self.project else set()
        for track in self.sequence.tracks if self.sequence else []:
            for clip in track.clips:
                if clip.creative_settings.get("audio_studio_placement"):
                    known.add(clip.media_id)
        return known

    def _validate(self):
        issues=TimelineValidator().validate(self.sequence,self._known_media_ids())
        self.status.setText("Timeline valid." if not issues else " · ".join(issue.message for issue in issues))
    def _compile(self):
        try:
            ir=TimelineCompiler().compile(self.sequence,self._known_media_ids())
            self.status.setText(f"Render IR ready · {len(ir['tracks'])} tracks · {ir['sequence']['duration_frames']} frames")
        except Exception as exc: QMessageBox.warning(self,"Compile failed",str(exc))
    def apply_ai_plan(self, plan):
        from ai.edit_plans.timeline_adapter import build_timeline_clips
        if not self.project or not self.sequence or not self.service: raise RuntimeError("Open a project before applying an AI plan")
        assets = {asset.id: asset for asset in self.media_repository.list_for_project(self.project.id)}
        prepared = build_timeline_clips(plan, self.sequence, assets)
        tracks = {}
        for kind, clip in prepared:
            track = tracks.get(kind) or next((item for item in self.sequence.tracks if item.kind == kind and not item.locked), None)
            if track is None:
                track = Track.create(f"{kind.title()} AI", kind); tracks[kind] = track
            if any(not (clip.end <= existing.position or clip.position >= existing.end) for existing in track.clips):
                raise ValueError(f"AI suggestion overlaps an existing clip on track {track.name}")
            if any(other_kind == kind and not (clip.end <= other.position or clip.position >= other.end) for other_kind, other in prepared if other.id != clip.id):
                raise ValueError(f"AI suggestions overlap each other on the {kind} track")
        for track in tracks.values(): self.sequence.tracks.append(track)
        applied = []
        for kind, clip in prepared:
            track = tracks.get(kind) or next(item for item in self.sequence.tracks if item.kind == kind and not item.locked)
            self.service.execute(CallableCommand(lambda tr=track, cl=clip: insert_clip(tr, cl), lambda tr=track, cl=clip: delete_clip(tr, cl.id)))
            applied.append(clip.id)
        self.refresh()
        self.status.setText(f"Applied {len(applied)} AI suggestion(s) as editable timeline clips.")
        return applied

    def save_to_project(self):
        if self.project and self.sequence: self.repository.save(self.project,self.sequence)


    def _export(self):
        if not self.project or not self.sequence:
            QMessageBox.information(self, "Export", "Open a project and build a timeline first.")
            return
        destination, _ = QFileDialog.getSaveFileName(
            self, "Export timeline", self.sequence.name + ".mp4", "MP4 video (*.mp4)"
        )
        if not destination:
            return
        if not destination.lower().endswith(".mp4"):
            destination += ".mp4"
        try:
            from creative.render import render_timeline_recursive
            assets = self.media_repository.list_for_project(self.project.id)
            media_paths = {asset.id: asset.original_path for asset in assets}
            audio_panel=getattr(self.window(),"audio_studio_panel",None)
            for track in self.sequence.tracks:
                for clip in track.clips:
                    if clip.creative_settings.get("audio_studio_placement"):
                        if audio_panel is None:
                            raise RuntimeError("Audio Studio catalog is unavailable for SFX export")
                        record=audio_panel.catalog.assets.get(clip.media_id)
                        media_paths[clip.media_id]=str((audio_panel.catalog.assets.directory/record.relative_path).resolve(strict=True))
            sequence_lookup = self.repository.load_sequence_lookup(self.project)
            result = render_timeline_recursive(self.sequence, sequence_lookup, media_paths, destination)
            self.status.setText(f"Timeline export complete: {result}")
            QMessageBox.information(self, "Export complete", f"Video saved to:\n{result}")
        except Exception as exc:
            QMessageBox.warning(self, "Timeline export failed", str(exc))
