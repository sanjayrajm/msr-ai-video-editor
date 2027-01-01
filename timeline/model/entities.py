"""Sequence, track, clip, marker, transition and keyframe domain objects."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from typing import Any
import uuid

from timeline.model.nested import NestedSequenceRef

TIMELINE_SCHEMA_VERSION=1

def new_id() -> str: return str(uuid.uuid4())

@dataclass
class Keyframe:
    frame: int
    value: float
    interpolation: str="linear"

@dataclass
class Clip:
    id: str
    media_id: str
    position: int
    source_in: int
    source_out: int
    name: str="Clip"
    enabled: bool=True
    volume: list[Keyframe]=field(default_factory=list)
    opacity: list[Keyframe]=field(default_factory=list)
    group_id: str | None=None
    creative_settings: dict[str, Any]=field(default_factory=dict)
    @property
    def duration(self) -> int: return self.source_out-self.source_in
    @property
    def end(self) -> int: return self.position+self.duration
    @classmethod
    def create(cls,media_id: str,position: int,source_in: int,source_out: int,name: str="Clip") -> "Clip":
        if position<0 or source_in<0 or source_out<=source_in: raise ValueError("Invalid clip frame range")
        return cls(new_id(),media_id,position,source_in,source_out,name)

@dataclass
class Track:
    id: str
    name: str
    kind: str="video"
    clips: list[Clip]=field(default_factory=list)
    muted: bool=False
    solo: bool=False
    visible: bool=True
    locked: bool=False
    @classmethod
    def create(cls,name: str,kind: str="video") -> "Track":
        if kind not in {"video","audio"}: raise ValueError("Track kind must be video or audio")
        return cls(new_id(),name,kind)

@dataclass
class Marker:
    id: str
    frame: int
    name: str="Marker"
    color: str="#F59E0B"

@dataclass
class Transition:
    id: str
    left_clip_id: str
    right_clip_id: str
    duration: int
    kind: str="crossfade"

@dataclass
class Sequence:
    id: str
    name: str
    fps_num: int=30
    fps_den: int=1
    width: int=1920
    height: int=1080
    tracks: list[Track]=field(default_factory=list)
    markers: list[Marker]=field(default_factory=list)
    transitions: list[Transition]=field(default_factory=list)
    nested_sequences: list[dict[str,Any]]=field(default_factory=list)
    schema_version: int=TIMELINE_SCHEMA_VERSION
    nested_sequence_refs: list[NestedSequenceRef]=field(default_factory=list)
    @property
    def frame_rate(self) -> Fraction: return Fraction(self.fps_num,self.fps_den)
    @property
    def duration_frames(self) -> int:
        clip_end=max((clip.end for track in self.tracks for clip in track.clips),default=0)
        nested_end=max((item.end for item in self.nested_sequence_refs if item.enabled),default=0)
        return max(clip_end,nested_end)
    @classmethod
    def create(cls,name: str,fps_num: int=30,fps_den: int=1,width: int=1920,height: int=1080) -> "Sequence":
        if fps_num<=0 or fps_den<=0 or width<=0 or height<=0: raise ValueError("Invalid sequence settings")
        return cls(new_id(),name,fps_num,fps_den,width,height)
    def to_dict(self) -> dict[str,Any]: return asdict(self)
    @classmethod
    def from_dict(cls,data: dict[str,Any]) -> "Sequence":
        if int(data.get("schema_version",0))!=TIMELINE_SCHEMA_VERSION: raise ValueError("Unsupported timeline schema version")
        tracks=[]
        for raw in data.get("tracks",[]):
            clips=[]
            for c in raw.get("clips",[]):
                c=dict(c); c["volume"]=[Keyframe(**x) for x in c.get("volume",[])]; c["opacity"]=[Keyframe(**x) for x in c.get("opacity",[])]; c.setdefault("creative_settings", {}); clips.append(Clip(**c))
            tracks.append(Track(id=raw["id"],name=raw["name"],kind=raw["kind"],clips=clips,muted=raw.get("muted",False),solo=raw.get("solo",False),visible=raw.get("visible",True),locked=raw.get("locked",False)))
        nested_refs=[NestedSequenceRef.from_dict(item) for item in data.get("nested_sequence_refs",[])]
        return cls(id=data["id"],name=data["name"],fps_num=data["fps_num"],fps_den=data["fps_den"],width=data["width"],height=data["height"],tracks=tracks,markers=[Marker(**m) for m in data.get("markers",[])],transitions=[Transition(**t) for t in data.get("transitions",[])],nested_sequences=data.get("nested_sequences",[]),schema_version=data["schema_version"],nested_sequence_refs=nested_refs)
