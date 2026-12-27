import pytest
from fractions import Fraction
from timeline.model.entities import Clip,Sequence,Track
from timeline.operations.editing import insert_clip,move_clip,trim_clip,split_clip,duplicate_clip,delete_clip,ripple_delete,snap_frame,snapping_points,slip_clip,roll_edit,slide_clip,group_clips,set_keyframe,seconds_to_frames,frames_to_seconds
from timeline.validation.validator import TimelineValidator
from timeline.serialization.repository import TimelineRepository
from timeline.compiler.compiler import TimelineCompiler,TimelineCompileError
from timeline.commands.base import CallableCommand,CommandHistory

def setup():
    seq=Sequence.create("Test",30000,1001); track=Track.create("V1"); seq.tracks.append(track); clip=Clip.create("media-1",0,0,100,"A"); insert_clip(track,clip); return seq,track,clip

def test_rational_timebase_and_frame_positions():
    seq,track,clip=setup()
    assert seq.frame_rate.numerator==30000 and seq.frame_rate.denominator==1001
    assert seconds_to_frames(1.0,seq)==30
    assert frames_to_seconds(30,seq)==Fraction(1001,1000)
    assert clip.end==100

def test_split_duplicate_delete_and_ripple():
    seq,t,c=setup(); right=split_clip(t,c.id,40)
    assert (c.duration,right.position,right.duration)==(40,40,60)
    copy=duplicate_clip(t,right.id,100); assert copy.position==100
    delete_clip(t,copy.id); ripple_delete(t,right.id)
    assert c.end==40 and not t.clips[1:]

def test_move_and_trim_preserve_ranges_and_reject_overlap():
    _,t,c=setup(); other=Clip.create("media-2",150,0,50,"B"); insert_clip(t,other)
    move_clip(t,c.id,20); assert c.source_in==0 and c.source_out==100
    with pytest.raises(ValueError): move_clip(t,c.id,80)
    with pytest.raises(ValueError): trim_clip(t,c.id,0,200)

def test_snap_and_validation():
    seq,t,c=setup(); assert snap_frame(103,[0,100,200],5)==100
    assert 100 in snapping_points(seq)
    assert not TimelineValidator().validate(seq,{"media-1"})
    assert TimelineValidator().validate(seq,set())[0].code=="missing_media"

def test_undo_redo():
    value=[]; history=CommandHistory(); command=CallableCommand(lambda:value.append(1),lambda:value.pop())
    history.execute(command); assert value==[1]; history.undo(); assert value==[]
    history.redo(); assert value==[1]

def test_timeline_serialization_and_render_ir():
    seq,t,c=setup(); project=type("Project",(),{"timeline":{}})()
    repo=TimelineRepository(); repo.save(project,seq); loaded=repo.load(project)
    assert loaded.tracks[0].clips[0].id==c.id
    ir=TimelineCompiler().compile(loaded,{"media-1"})
    assert ir["schema"]=="msr.render-ir" and ir["sequence"]["duration_frames"]==100
    with pytest.raises(TimelineCompileError): TimelineCompiler().compile(loaded,set())

def test_slip_roll_slide_and_keyframes():
    _,t,a=setup(); b=Clip.create("m2",100,0,100,"B"); c=Clip.create("m3",200,0,100,"C")
    insert_clip(t,b); insert_clip(t,c)
    slip_clip(t,b.id,10); assert (b.source_in,b.source_out)==(10,110)
    roll_edit(t,a.id,b.id,5); assert a.source_out==105 and b.position==105 and b.source_in==15
    slide_clip(t,b.id,2); assert b.position==107 and a.source_out==107 and c.source_in==2
    set_keyframe(b,"opacity",3,.5); assert b.opacity[0].value==.5
    group_clips([t],{a.id,b.id},"group-1"); assert a.group_id==b.group_id=="group-1"
