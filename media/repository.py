"""SQLite persistence for imported media assets."""
from __future__ import annotations
import json, sqlite3
from media.models import MediaAsset

class MediaRepository:
    def __init__(self, connection: sqlite3.Connection): self.connection=connection
    def add(self, asset: MediaAsset) -> None:
        with self.connection:
            self.connection.execute("""INSERT INTO media_assets(id,project_id,original_path,fingerprint,media_type,metadata_json,import_status,thumbnail_path,waveform_path,proxy_path,last_verified_at) VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET original_path=excluded.original_path,fingerprint=excluded.fingerprint,media_type=excluded.media_type,metadata_json=excluded.metadata_json,import_status=excluded.import_status,last_verified_at=excluded.last_verified_at""",(asset.id,asset.project_id,asset.original_path,asset.fingerprint,asset.media_type,json.dumps(asset.metadata.__dict__),asset.import_status,asset.thumbnail_path,asset.waveform_path,asset.proxy_path,asset.last_verified_at))
    def list_for_project(self, project_id: str, query: str="", media_type: str="all", sort: str="name") -> list[MediaAsset]:
        order={"name":"original_path COLLATE NOCASE","duration":"json_extract(metadata_json,'$.duration') DESC","newest":"last_verified_at DESC"}.get(sort,"original_path COLLATE NOCASE")
        sql="SELECT * FROM media_assets WHERE project_id=?"; args=[project_id]
        if query: sql+=" AND original_path LIKE ?"; args.append(f"%{query}%")
        if media_type!="all": sql+=" AND media_type=?"; args.append(media_type)
        return [MediaAsset.from_row(r) for r in self.connection.execute(sql+f" ORDER BY {order}",args)]
    def find_missing(self, project_id: str | None=None) -> list[MediaAsset]:
        from pathlib import Path
        sql="SELECT id,original_path FROM media_assets WHERE import_status='ready'"; args=[]
        if project_id: sql+=" AND project_id=?"; args.append(project_id)
        missing=[row["id"] for row in self.connection.execute(sql,args) if not Path(row["original_path"]).is_file()]
        with self.connection:
            self.connection.executemany("UPDATE media_assets SET import_status='missing' WHERE id=?",[(asset_id,) for asset_id in missing])
        query="SELECT * FROM media_assets WHERE import_status='missing'"; params=[]
        if project_id: query+=" AND project_id=?"; params.append(project_id)
        return [MediaAsset.from_row(row) for row in self.connection.execute(query,params)]
    def set_derived(self, asset_id: str, kind: str, path: str) -> None:
        column={"thumbnail":"thumbnail_path","waveform":"waveform_path","proxy":"proxy_path"}.get(kind)
        if not column: raise ValueError(f"Unknown derived media kind: {kind}")
        with self.connection: self.connection.execute(f"UPDATE media_assets SET {column}=? WHERE id=?",(path,asset_id))
    def mark_missing(self, asset_id: str) -> None:
        with self.connection: self.connection.execute("UPDATE media_assets SET import_status='missing' WHERE id=?",(asset_id,))
    def relink(self, asset_id: str, path: str, fingerprint: str, metadata_json: str) -> None:
        with self.connection: self.connection.execute("UPDATE media_assets SET original_path=?,fingerprint=?,metadata_json=?,import_status='ready' WHERE id=?",(path,fingerprint,metadata_json,asset_id))
