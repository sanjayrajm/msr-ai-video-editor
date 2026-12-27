"""Project lifecycle, recent-project tracking and recovery snapshots."""
from __future__ import annotations
import json, logging, shutil
from pathlib import Path
from core.config.settings import AppSettings
from core.events.bus import EventBus
from project.model import Project
from storage.database.connection import Database
logger=logging.getLogger(__name__)

class ProjectService:
    def __init__(self, settings:AppSettings, database:Database, events:EventBus):
        self.settings,self.database,self.events=settings,database,events
        self.current=None
        self.current_path=None

    def create(self,name:str,path:Path)->Project:
        if path.exists(): raise FileExistsError(f"Project file already exists: {path}")
        p=Project.create(name,self.settings.default_fps_num,self.settings.default_fps_den,
                         self.settings.default_width,self.settings.default_height)
        p.save(path); self._record(p,path); self.current,self.current_path=p,path
        self.events.publish("project.opened",p); return p

    def open(self,path:Path)->Project:
        p=Project.load(path); self._record(p,path); self.current,self.current_path=p,path
        self.events.publish("project.opened",p); return p

    def save(self)->None:
        if self.current is None or self.current_path is None: raise RuntimeError("No project is currently open")
        self._backup(self.current_path); self.current.save(self.current_path)
        self._record(self.current,self.current_path); self.events.publish("project.saved",self.current)

    def autosave(self)->Path|None:
        if self.current is None: return None
        folder=self.settings.data_dir/"recovery"; folder.mkdir(parents=True,exist_ok=True)
        target=folder/f"{self.current.id}.autosave.json"
        target.write_text(json.dumps(self.current.to_dict(),indent=2),encoding="utf-8")
        return target

    def close(self)->None:
        if self.current is not None: self.events.publish("project.closed",self.current)
        self.current=self.current_path=None

    def recent(self,limit:int=10)->list[dict]:
        rows=self.database.connection.execute(
            "SELECT id,name,file_path,updated_at FROM projects ORDER BY updated_at DESC LIMIT ?",(limit,)
        ).fetchall()
        return [dict(row) for row in rows]

    def _record(self,p:Project,path:Path)->None:
        with self.database.connection:
            self.database.connection.execute(
                "INSERT INTO projects(id,name,file_path,created_at,updated_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name,file_path=excluded.file_path,updated_at=excluded.updated_at",
                (p.id,p.name,str(path.resolve()),p.created_at,p.updated_at))

    def _backup(self,path:Path)->None:
        if not path.exists(): return
        folder=self.settings.data_dir/"backups"; folder.mkdir(parents=True,exist_ok=True)
        stamp=self.current.updated_at.replace(":","-")
        shutil.copy2(path,folder/f"{path.stem}.{stamp}.bak")
        backups=sorted(folder.glob(f"{path.stem}.*.bak"),key=lambda x:x.stat().st_mtime)
        for old in backups[:-self.settings.backup_count]: old.unlink(missing_ok=True)
