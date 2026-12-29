"""Rights-aware SFX catalog and frame-accurate placement contracts."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
import math
from pathlib import Path
from creative.assets import AssetCatalog, AssetRecord

class SFXCategory(str, Enum):
    UI="ui"; WHOOSH="whoosh"; RISER="riser"; IMPACT="impact"; HIT="hit"
    TRANSITION="transition"; AMBIENCE="ambience"; NATURE="nature"; CROWD="crowd"
    MACHINERY="machinery"; FOLEY="foley"; ALERT="alert"; CINEMATIC="cinematic"
    GAMING="gaming"; OTHER="other"

@dataclass(frozen=True)
class SFXItem:
    asset: AssetRecord
    category: SFXCategory
    duration_seconds: float | None = None
    tags: tuple[str, ...] = ()
    def __post_init__(self):
        if self.asset.kind.lower() not in {"sfx","audio","sound"}: raise ValueError("SFX item must reference audio")
        if self.duration_seconds is not None and (isinstance(self.duration_seconds,bool) or not math.isfinite(self.duration_seconds) or self.duration_seconds<=0): raise ValueError("SFX duration must be positive and finite")
        if len(set(tag.casefold() for tag in self.tags)) != len(self.tags): raise ValueError("SFX tags must be unique")
    @property
    def distribution_ready(self): return self.asset.distribution_ready

class SFXCatalog:
    """Searchable SFX facade over the shared provenance-aware asset catalog."""
    def __init__(self, assets: AssetCatalog): self.assets=assets
    def import_sfx(self, source_path: str|Path, *, asset_id: str, name: str, category: SFXCategory, source: str, author: str, license_id: str, license_url: str="", attribution: str="", allowed_uses: tuple[str,...]=("personal",), rights_status: str="review_required", tags: tuple[str,...]=()) -> SFXItem:
        record=self.assets.import_file(source_path,asset_id=asset_id,name=name,kind="sfx",source=source,author=author,license_id=license_id,license_url=license_url,attribution=attribution,allowed_uses=allowed_uses,rights_status=rights_status)
        item=SFXItem(record,category,tags=tags)
        self.set_metadata(asset_id,category=category,tags=tags)
        return item
    def search(self, query: str="", *, category: SFXCategory|None=None, include_unreviewed: bool=True) -> list[SFXItem]:
        import json
        needle=query.strip().casefold(); matches=[]
        for record in self.assets.list_records():
            if record.kind.lower() not in {"sfx","audio","sound"}: continue
            if not include_unreviewed and not record.distribution_ready: continue
            if needle and needle not in " ".join((record.name,record.asset_id,record.source,record.author)).casefold(): continue
            path=self.assets.directory/"sfx"/f"{record.asset_id}.json"
            selected=SFXCategory.OTHER; tags=(); duration=None
            if path.exists():
                data=json.loads(path.read_text(encoding="utf-8")); selected=SFXCategory(data["category"])
                tags=tuple(data.get("tags",())); duration=data.get("duration_seconds")
            if category is not None and selected != category: continue
            matches.append(SFXItem(record,selected,duration,tags))
        return sorted(matches,key=lambda item:(item.category.value,item.asset.name.casefold()))
    def set_metadata(self, asset_id: str, *, category: SFXCategory, tags: tuple[str,...]=(), duration_seconds: float|None=None) -> SFXItem:
        import json
        record=self.assets.get(asset_id); item=SFXItem(record,category,duration_seconds,tags)
        folder=self.assets.directory/"sfx"; folder.mkdir(parents=True,exist_ok=True)
        target=folder/f"{asset_id}.json"; temporary=target.with_suffix(".json.tmp")
        temporary.write_text(json.dumps({"version":1,"category":category.value,"tags":list(tags),"duration_seconds":duration_seconds},indent=2,sort_keys=True)+"\n",encoding="utf-8")
        temporary.replace(target); return item

@dataclass(frozen=True)
class SFXPlacement:
    asset_id: str
    start_frame: int
    duration_frames: int
    gain_db: float=0.0
    fade_in_frames: int=0
    fade_out_frames: int=0
    ducking_db: float=0.0
    def __post_init__(self):
        if not self.asset_id.strip(): raise ValueError("SFX asset id is required")
        values=(self.start_frame,self.duration_frames,self.fade_in_frames,self.fade_out_frames)
        if any(isinstance(v,bool) or not isinstance(v,int) for v in values): raise ValueError("SFX frame values must be integers")
        if self.start_frame<0 or self.duration_frames<=0: raise ValueError("SFX start must be non-negative and duration positive")
        if min(self.fade_in_frames,self.fade_out_frames)<0 or self.fade_in_frames+self.fade_out_frames>self.duration_frames: raise ValueError("SFX fades exceed placement duration")
        if not math.isfinite(self.gain_db) or not -60<=self.gain_db<=24: raise ValueError("SFX gain must be between -60 and 24 dB")
        if not math.isfinite(self.ducking_db) or not -36<=self.ducking_db<=0: raise ValueError("Ducking must be between -36 and 0 dB")
