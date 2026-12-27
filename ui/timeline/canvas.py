"""Interactive multitrack timeline canvas with clip blocks and drag-to-move."""
from PySide6.QtCore import Qt,Signal
from PySide6.QtGui import QColor,QBrush,QPen
from PySide6.QtWidgets import QWidget,QVBoxLayout,QGraphicsView,QGraphicsScene,QGraphicsRectItem,QGraphicsTextItem
from timeline.model.entities import Sequence

class TimelineView(QGraphicsView):
    clipActivated=Signal(str,str)
    clipMoved=Signal(str,str,int)
    def __init__(self,parent=None):
        self.scene=QGraphicsScene()
        super().__init__(self.scene,parent)
        self.setRenderHints(self.renderHints())
        self.setMinimumHeight(230); self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self._drag=None; self._scale=3.0; self._left=125; self._top=42; self._row=54
        self.setBackgroundBrush(QBrush(QColor("#151922")))
    def set_sequence(self,sequence: Sequence | None):
        self.scene.clear()
        if sequence is None: return
        duration=max(sequence.duration_frames,100)
        self.scene.setSceneRect(0,0,self._left+duration*self._scale+80,self._top+len(sequence.tracks)*self._row+35)
        for frame in range(0,duration+1,max(1,round(50))):
            x=self._left+frame*self._scale
            self.scene.addLine(x,25,x,self._top+len(sequence.tracks)*self._row,QPen(QColor("#303846"),1))
            label=self.scene.addText(str(frame)); label.setDefaultTextColor(QColor("#9AA6B2")); label.setPos(x,4)
        for index,track in enumerate(sequence.tracks):
            y=self._top+index*self._row
            self.scene.addRect(0,y,self._left-5,self._row-2,QPen(QColor("#303846")),QBrush(QColor("#202733")))
            name=self.scene.addText(track.name+("  🔒" if track.locked else "")+("  M" if track.muted else "")); name.setDefaultTextColor(QColor("#E2E8F0")); name.setPos(8,y+12)
            self.scene.addRect(self._left,y,duration*self._scale,self._row-2,QPen(QColor("#303846")),QBrush(QColor("#1B222D")))
            for clip in track.clips:
                x=self._left+clip.position*self._scale; width=max(8,clip.duration*self._scale)
                color=QColor("#2563EB") if track.kind=="video" else QColor("#0D9488")
                item=QGraphicsRectItem(x,y+5,width,self._row-12)
                item.setBrush(QBrush(color)); item.setPen(QPen(QColor("#93C5FD"),1)); item.setData(0,clip.id); item.setData(1,track.id); item.setToolTip(f"{clip.name}\nStart: {clip.position}\nDuration: {clip.duration} frames")
                self.scene.addItem(item)
                title=self.scene.addText(clip.name); title.setDefaultTextColor(QColor("#FFFFFF")); title.setPos(x+5,y+14); title.setTextWidth(max(20,width-10)); title.setData(0,clip.id); title.setData(1,track.id)
        for marker in sequence.markers:
            x=self._left+marker.frame*self._scale
            self.scene.addLine(x,22,x,self._top+len(sequence.tracks)*self._row,QPen(QColor("#F59E0B"),2))
    def mousePressEvent(self,event):
        item=self.itemAt(event.position().toPoint())
        while item and item.data(0) is None: item=item.parentItem()
        if item and item.data(0):
            self._drag=(str(item.data(0)),str(item.data(1)),event.position().x(),int(item.sceneBoundingRect().x()))
            self.clipActivated.emit(self._drag[1],self._drag[0])
        super().mousePressEvent(event)
    def mouseReleaseEvent(self,event):
        if self._drag:
            clip_id,track_id,start_x,original_x=self._drag
            delta=round((event.position().x()-start_x)/self._scale)
            if delta: self.clipMoved.emit(track_id,clip_id,max(0,round((original_x-self._left)/self._scale)+delta))
            self._drag=None
        super().mouseReleaseEvent(event)

class TimelineCanvas(QWidget):
    clipActivated=Signal(str,str)
    clipMoved=Signal(str,str,int)
    def __init__(self,parent=None):
        super().__init__(parent); layout=QVBoxLayout(self); self.view=TimelineView(); self.view.clipActivated.connect(self.clipActivated); self.view.clipMoved.connect(self.clipMoved); layout.addWidget(self.view)
    def set_sequence(self,sequence): self.view.set_sequence(sequence)
